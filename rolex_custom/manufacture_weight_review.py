from collections import defaultdict
from decimal import Decimal

import frappe
from frappe import _
from frappe.utils import flt


def summarize(doc, *, bright_codes=None, precision=None):
	items = doc.get("items") or []
	if bright_codes is None:
		item_codes = {row.item_code for row in items if row.item_code and row.t_warehouse}
		bright_codes = set(
			frappe.get_all(
				"Item", filters={"name": ["in", list(item_codes)], "item_group": "Bright Bar"}, pluck="name"
			)
		) if item_codes else set()
	if precision is None:
		precision = items[0].precision("transfer_qty") if items else 3
	totals = defaultdict(lambda: defaultdict(Decimal))
	for row in items:
		qty = Decimal(str(flt(row.transfer_qty, precision)))
		if not qty:
			continue
		unit = row.stock_uom or _("Unknown UOM")
		unit = "Kg" if unit.casefold() == "kg" else unit
		if row.s_warehouse:
			totals[unit]["input"] += qty
		if row.t_warehouse:
			category = "other"
			if row.item_code == "PROCESS LOSS":
				category = "process_loss"
			elif row.item_code == "METAL_SCRAP":
				category = "scrap"
			elif row.get("is_finished_item"):
				category = "finished"
			totals[unit][category] += qty

	is_bright = any(row.t_warehouse and row.item_code in bright_codes for row in items)
	# Header loss has the finished item's stock UOM. Prefer explicit loss rows
	# whenever present, so the header and stock line are never counted twice.
	finished_units = {row.stock_uom for row in items if row.t_warehouse and row.get("is_finished_item")}
	header_loss = flt(doc.get("process_loss_qty"), precision)
	has_loss_row = any(row.t_warehouse and row.item_code == "PROCESS LOSS" for row in items)
	unassigned_loss = False
	if header_loss and not has_loss_row:
		if len(finished_units) == 1 and None not in finished_units and "" not in finished_units:
			unit = next(iter(finished_units))
			unit = "Kg" if unit.casefold() == "kg" else unit
			totals[unit]["process_loss"] += Decimal(str(header_loss))
		else:
			unassigned_loss = True

	rows = []
	for unit, values in sorted(totals.items()):
		output = sum(values[key] for key in ("finished", "scrap", "process_loss", "other"))
		rows.append({
			"uom": unit,
			**{key: float(values[key]) for key in ("input", "finished", "scrap", "process_loss", "other")},
			"output": float(output),
			"difference": display_quantity(values["input"] - output, precision),
		})
	kg = next((row for row in rows if row["uom"] == "Kg"), None)
	error = None
	if is_bright:
		if not kg or len(rows) != 1 or unassigned_loss:
			error = _("Bright Bar manufacture requires all input and output quantities in Kg.")
		elif kg["difference"] != "0":
			error = _("Correct the weight difference of {0} kg before submitting. The difference is input minus accounted output.").format(kg["difference"])
	return {"rows": rows, "error": error, "precision": precision, "unassigned_loss": header_loss if unassigned_loss else 0}


def display_quantity(value, precision):
	value = flt(value, precision)
	return format(value, f".{precision}f").rstrip("0").rstrip(".") if value and precision else str(int(value))


@frappe.whitelist()
def preview_stock_entry(document):
	data = frappe.parse_json(document)
	if data.get("doctype") != "Stock Entry":
		frappe.throw(_("Expected a Stock Entry."))
	doc = frappe.get_doc(data)
	if doc.get("__islocal") or not doc.name:
		doc.check_permission("create")
	else:
		frappe.get_doc("Stock Entry", doc.name).check_permission("submit")
	if doc.purpose == "Manufacture":
		return summarize(doc)


def validate_bright_bar_submission(doc, method=None):
	if doc.purpose == "Manufacture":
		error = summarize(doc)["error"]
		if error:
			frappe.throw(error, title=_("Manufacture Weight Difference"))
