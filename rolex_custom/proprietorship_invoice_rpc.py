"""Request-owned retries for proprietorship invoice submission RPCs."""

import frappe
from frappe.client import submit as native_submit
from frappe.desk.form.save import savedocs as native_savedocs

from rolex_custom.proprietorship_invoice_numbering import COMPANY, DRAFT_PREFIX as SALES_DRAFT_PREFIX

from rolex_custom.proprietorship_purchase_numbering import DRAFT_PREFIX as PURCHASE_DRAFT_PREFIX

MAX_ATTEMPTS = 3
DRAFT_PREFIXES = {
    "Sales Invoice": SALES_DRAFT_PREFIX,
    "Purchase Invoice": PURCHASE_DRAFT_PREFIX,
}


def _submit_with_retry(handler, doc, *args):
    payload = frappe.parse_json(doc) if isinstance(doc, str) else doc
    draft_prefix = DRAFT_PREFIXES.get(payload.get("doctype")) if isinstance(payload, dict) else None
    if not (
        draft_prefix
        and payload.get("company") == COMPANY
        and isinstance(payload.get("name"), str)
        and payload["name"].startswith(draft_prefix)
        and getattr(frappe.local, "request", None) is not None
    ):
        return handler(doc, *args)

    for attempt in range(MAX_ATTEMPTS):
        try:
            return handler(doc, *args)
        except frappe.QueryDeadlockError as exc:
            if (
                attempt == MAX_ATTEMPTS - 1
                or not getattr(exc, "prop_invoice_prewrite_conflict", False)
                or frappe.db.transaction_writes
            ):
                raise
            # A savepoint retains the old read view. Chain a full rollback at
            # this request boundary only if no database writes have occurred.
            # Frappe also discards callbacks registered on the old transaction.
            frappe.db.rollback(chain=True)


@frappe.whitelist(methods=["POST", "PUT"])
def savedocs(doc: str, action: str):
    if action != "Submit":
        return native_savedocs(doc, action)
    return _submit_with_retry(native_savedocs, doc, action)


@frappe.whitelist(methods=["POST", "PUT"])
def submit(doc: str | dict):
    return _submit_with_retry(native_submit, doc)

