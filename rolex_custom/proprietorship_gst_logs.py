"""Enforce company boundaries for selected users of India Compliance GST logs."""

import frappe

from rolex_custom.proprietorship_invoice_numbering import COMPANY

OPERATOR = "rlxprophbl@gmail.com"
PARTNERSHIP_USERS = frozenset({"office.rolex@gmail.com", "yjn.backup@gmail.com"})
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


def visibility_reference_doctypes(log_type):
    if log_type == "e-Invoice Log":
        return ("Sales Invoice", "Purchase Invoice")
    if log_type == "e-Waybill Log":
        from india_compliance.gst_india.constants.e_waybill import PERMITTED_DOCTYPES

        return PERMITTED_DOCTYPES
    return ()


def get_permission_query_conditions(user=None, doctype=None):
    if (user or frappe.session.user) not in PARTNERSHIP_USERS:
        return ""

    log = frappe.qb.DocType(doctype)
    conditions = []
    for reference_doctype in visibility_reference_doctypes(doctype):
        reference = frappe.qb.DocType(reference_doctype)
        proprietor_reference = (
            frappe.qb.from_(reference)
            .select(reference.name)
            .where(log.reference_doctype == reference_doctype)
            .where(reference.name == log.reference_name)
            .where(reference.company == COMPANY)
        )
        conditions.append(f"not exists ({proprietor_reference.get_sql()})")
    return " and ".join(conditions)


def is_proprietor_log(doc):
    reference_doctype, reference_name = (doc.get(field) for field in REFERENCE_FIELDS)
    return (
        bool(reference_name)
        and reference_doctype in visibility_reference_doctypes(doc.doctype)
        and frappe.db.get_value(reference_doctype, reference_name, "company") == COMPANY
    )


def guard_share(doc, method, share):
    if share.read and (share.everyone or share.user in PARTNERSHIP_USERS) and is_proprietor_log(doc):
        frappe.throw("You are not permitted to share this GST log with the selected users.", frappe.PermissionError)


def has_permission(doc, ptype, user=None):
    user = user or frappe.session.user
    if user in PARTNERSHIP_USERS and is_proprietor_log(doc):
        # A False result can be overridden by a native document share.
        frappe.throw("You are not permitted to access this GST log.", frappe.PermissionError)

    if user != OPERATOR or ptype not in LOG_WRITE_PERMISSIONS:
        return True

    # Frappe still checks the native role permissions for this log.
    return log_change_is_allowed(doc)


def guard_change(doc, method=None):
    # The native GST workflows also save logs with ignore_permissions and refresh
    # e-Waybills with db_set. These events run before either write reaches the DB.
    if frappe.session.user == OPERATOR and not log_change_is_allowed(doc):
        frappe.throw("You can change GST logs only for ROLEX-INDIA(PROP) documents.", frappe.PermissionError)
