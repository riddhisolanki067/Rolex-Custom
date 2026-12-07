"""Apply company ownership to GST log changes by the proprietor operator."""

import frappe

from rolex_custom.proprietorship_invoice_numbering import COMPANY

OPERATOR = "rlxprophbl@gmail.com"
REFERENCE_FIELDS = ("reference_doctype", "reference_name")
LOG_WRITE_PERMISSIONS = {"create", "write", "delete"}


def reference_is_allowed(log_type, reference_doctype, reference_name):
    if log_type == "e-Invoice Log":
        supported = ("Sales Invoice",)
    else:
        from india_compliance.gst_india.constants.e_waybill import PERMITTED_DOCTYPES

        supported = PERMITTED_DOCTYPES

    return (
        reference_doctype in supported
        and bool(reference_name)
        and frappe.db.get_value(reference_doctype, reference_name, "company") == COMPANY
    )


def log_change_is_allowed(doc):
    proposed = tuple(doc.get(field) for field in REFERENCE_FIELDS)
    if not reference_is_allowed(doc.doctype, *proposed):
        return False

    # India Compliance can update a log by its IRN/e-Waybill number. Check
    # its saved reference as well as the one supplied by the current operation.
    saved = frappe.db.get_value(doc.doctype, doc.name, REFERENCE_FIELDS) if doc.name else None
    return not saved or saved == proposed or reference_is_allowed(doc.doctype, *saved)


def has_permission(doc, ptype, user=None):
    if (user or frappe.session.user) != OPERATOR or ptype not in LOG_WRITE_PERMISSIONS:
        return True

    # Frappe still checks the native role permissions for this log.
    return log_change_is_allowed(doc)


def guard_change(doc, method=None):
    # The native GST workflows also save logs with ignore_permissions and refresh
    # e-Waybills with db_set. These events run before either write reaches the DB.
    if frappe.session.user == OPERATOR and not log_change_is_allowed(doc):
        frappe.throw("You can change GST logs only for ROLEX-INDIA(PROP) documents.", frappe.PermissionError)
