from decimal import Decimal

import frappe
from frappe import _
from frappe.utils import flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"label": _("Stock Entry Number"), "fieldname": "stock_entry", "fieldtype": "Link", "options": "Stock Entry", "width": 200},
		{"label": _("Stock Entry Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 130},
		{"label": _("Input Value"), "fieldname": "input_value", "fieldtype": "Currency", "options": "currency", "width": 145},
		{"label": _("Output Value"), "fieldname": "output_value", "fieldtype": "Currency", "options": "currency", "width": 145},
		{"label": _("Net Difference"), "fieldname": "difference", "fieldtype": "Currency", "options": "currency", "width": 145},
	]
	if not (filters.company and filters.from_date and filters.to_date):
		return columns, []
	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date must be on or before To Date."))

	currency = frappe.get_cached_value("Company", filters.company, "default_currency")
	precision = frappe.get_meta("Stock Entry").get_field("total_incoming_value").precision
	precision = int(precision or frappe.db.get_default("currency_precision") or 2)
	results = []
	start = 0
	page_size = 500
	while True:
		entries = frappe.get_list(
			"Stock Entry",
			filters={
				"company": filters.company,
				"posting_date": ["between", [filters.from_date, filters.to_date]],
				"docstatus": 1,
				"purpose": "Manufacture",
			},
			fields=["name", "posting_date", "total_outgoing_value", "total_incoming_value"],
			order_by="posting_date desc, name desc",
			start=start,
			page_length=page_size,
		)
		for entry in entries:
			input_value = flt(entry.total_outgoing_value, precision)
			output_value = flt(entry.total_incoming_value, precision)
			difference = Decimal(str(output_value)) - Decimal(str(input_value))
			if difference:
				results.append({
					"stock_entry": entry.name,
					"posting_date": entry.posting_date,
					"input_value": input_value,
					"output_value": output_value,
					"difference": float(difference),
					"currency": currency,
				})
		if len(entries) < page_size:
			break
		start += page_size
	return columns, results, _("Net difference is output value minus input value. Additional manufacturing costs can create a valid difference.")
