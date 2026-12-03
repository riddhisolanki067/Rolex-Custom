from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import getdate

from rolex_custom.manufacture_weight_review import summarize


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"label": _("Stock Entry Number"), "fieldname": "stock_entry", "fieldtype": "Link", "options": "Stock Entry", "width": 200},
		{"label": _("Stock Entry Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 130},
		{"label": _("Input Qty (kg)"), "fieldname": "input_qty", "fieldtype": "Float", "width": 145},
		{"label": _("Accounted Output Qty (kg)"), "fieldname": "output_qty", "fieldtype": "Float", "width": 200},
		{"label": _("Net Qty Difference (kg)"), "fieldname": "difference", "fieldtype": "Float", "width": 180},
	]
	if not all((filters.company, filters.from_date, filters.to_date)):
		return columns, []
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date must be on or before To Date."))

	precision = frappe.new_doc("Stock Entry Detail").precision("transfer_qty")
	for column in columns[2:]:
		column["precision"] = precision
	bright_codes = set(frappe.get_all("Item", filters={"item_group": "Bright Bar"}, pluck="name"))
	if not bright_codes:
		return columns, []

	start = 0
	page_size = 500
	results = []
	uncomparable = 0
	while True:
		entries = frappe.get_list(
			"Stock Entry",
			filters={
				"company": filters.company, "docstatus": 1, "purpose": "Manufacture",
				"posting_date": ["between", [filters.from_date, filters.to_date]],
			},
			fields=["name", "posting_date", "process_loss_qty"],
			order_by="posting_date desc, name desc",
			start=start,
			page_length=page_size,
		)
		if not entries:
			break
		items_by_entry = defaultdict(list)
		# Read child rows only for Stock Entries returned by the permission-checked list.
		for item in frappe.get_all(
			"Stock Entry Detail",
			filters={"parent": ["in", [entry.name for entry in entries]], "parenttype": "Stock Entry", "parentfield": "items"},
			fields=["parent", "item_code", "stock_uom", "transfer_qty", "s_warehouse", "t_warehouse", "is_finished_item"],
		):
			items_by_entry[item.parent].append(item)

		for entry in entries:
			items = items_by_entry[entry.name]
			if not any(item.t_warehouse and item.is_finished_item and item.item_code in bright_codes for item in items):
				continue
			review = summarize(
				{"items": items, "process_loss_qty": entry.process_loss_qty},
				bright_codes=bright_codes,
				precision=precision,
			)
			if len(review["rows"]) != 1 or review["rows"][0]["uom"] != "Kg" or review["unassigned_loss"]:
				uncomparable += 1
				continue
			weight = review["rows"][0]
			difference = float(weight["difference"])
			if difference:
				results.append({
					"stock_entry": entry.name,
					"posting_date": entry.posting_date,
					"input_qty": weight["input"],
					"output_qty": weight["output"],
					"difference": difference,
				})
		if len(entries) < page_size:
			break
		start += page_size

	message = _("Net difference is input minus accounted output. Accounted output includes scrap and process loss counted once.")
	if uncomparable:
		message += " " + _("{0} entries were excluded because their weights could not be compared in kg.").format(uncomparable)
	return columns, results, message
