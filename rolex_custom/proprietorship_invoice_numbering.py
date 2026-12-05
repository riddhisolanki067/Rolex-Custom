"""Submission-time numbering for ROLEX-INDIA(PROP), FY 2026Ã¢â‚¬â€œ27."""

from datetime import date
import re

import frappe
from frappe.model.naming import getseries
from frappe.model.rename_doc import rename_doc
from frappe.utils import cint, getdate, get_datetime

COMPANY = "ROLEX-INDIA(PROP)"
DOCTYPE = "Sales Invoice"
DRAFT_PREFIX = "RPD-"
COUNTERS = {"26-27Rolex": 72, "26-27CR": 2}
FY_START = date(2026, 4, 1)
FY_END = date(2027, 4, 1)
_AUTHORIZATION = object()
FINAL_PATTERN = re.compile(r"(?:26-27Rolex|26-27CR)[0-9]+", re.IGNORECASE)


def initialize_counters():
    """Run explicitly before activation. Never lower an existing counter."""
    for prefix, floor in COUNTERS.items():
        current = frappe.db.get_value("Series", prefix, "current", order_by="name", for_update=True)
        highest = floor
        for name, company in frappe.get_all(
            DOCTYPE, filters={"name": ["like", prefix + "%"]}, fields=["name", "company"], as_list=True
        ):
            suffix = name[len(prefix):]
            if company != COMPANY or not name.startswith(prefix) or not suffix.isascii() or not suffix.isdigit():
                frappe.throw(f"Unexpected invoice {name} in the reserved prefix {prefix}.")
            highest = max(highest, int(suffix))
        if current is None and highest == floor:
            series = frappe.qb.DocType("Series")
            frappe.qb.into(series).columns("name", "current").insert(prefix, floor).run()
        elif current is None or current < highest:
            frappe.throw(f"The existing counter for {prefix} is below its required high-water mark.")


class ProprietorshipInvoiceNumbering:
    def set_new_name(self, force=False, set_name=None, set_child_names=True):
        if self.company == COMPANY:
            set_name = DRAFT_PREFIX + frappe.generate_hash(length=12)
        return super().set_new_name(
            force=force, set_name=set_name, set_child_names=set_child_names
        )

    def _save(self, ignore_permissions=None, ignore_version=None):
        if self.company != COMPANY or self.docstatus != 1 or not self.name:
            return super()._save(ignore_permissions, ignore_version)
        if not self.name.startswith(DRAFT_PREFIX) or self.is_new():
            return super()._save(ignore_permissions, ignore_version)

        # Use the standard write/submit permission checks before moving the draft.
        self.check_permission("write")
        self.check_permission("submit")
        posting_date = getdate(self.posting_date)
        if not FY_START <= posting_date < FY_END:
            frappe.throw("This proprietorship numbering is configured only for FY 2026Ã¢â‚¬â€œ27.")
        is_credit = cint(self.is_return) or self.get("custom_type") == "Credit Note"
        prefix = "26-27CR" if is_credit else "26-27Rolex"
        # Serialize both paths before locking a draft. Renaming rewrites
        # links and may have to lock rows belonging to another invoice.
        try:
            normal_prefix = "26-27Rolex"
            normal = frappe.db.get_value("Series", normal_prefix, "current", order_by="name", for_update=True)
            if normal is None or normal < COUNTERS[normal_prefix]:
                frappe.throw(f"The invoice counter for {normal_prefix} is not initialized.")
            if is_credit:
                current = frappe.db.get_value("Series", prefix, "current", order_by="name", for_update=True)
                if current is None or current < COUNTERS[prefix]:
                    frappe.throw(f"The invoice counter for {prefix} is not initialized.")

            draft_name = self.name
            draft = frappe.get_doc(DOCTYPE, draft_name, for_update=True)
        except frappe.QueryDeadlockError as exc:
            # This boundary has not allocated a number or run any posting hooks.
            exc.prop_invoice_prewrite_conflict = True
            raise
        if draft.company != COMPANY or draft.docstatus != 0:
            frappe.throw("Only a saved draft for this company can be numbered.")
        if get_datetime(self.modified) != get_datetime(draft.modified):
            frappe.throw("This draft was changed. Reload it before submitting.", frappe.TimestampMismatchError)

        savepoint = "prop_invoice_" + frappe.generate_hash(length=12)
        frappe.db.savepoint(savepoint)
        try:
            final_name = prefix + getseries(prefix, 1)
            draft.flags.prop_invoice_authorization = _AUTHORIZATION
            renamed = rename_doc(
                doc=draft,
                new=final_name,
                force=True,
                show_alert=False,
                rebuild_search=False,
            )

            if renamed != final_name:
                frappe.throw("An invoice rename hook changed the allocated number.")

            # Preserve incoming edits. Standard save reloads the renamed DB record
            # and updates child parents before running validation and posting.
            self.name = final_name
            self.modified = frappe.db.get_value(DOCTYPE, final_name, "modified")
            self.flags.prop_invoice_authorization = _AUTHORIZATION
            return super()._save(ignore_permissions, ignore_version)
        except frappe.QueryDeadlockError:
            # MariaDB can have discarded the savepoint along with the transaction.
            # Request or job error handling owns the full rollback.
            self.name = draft_name
            self.modified = draft.modified
            raise
        except Exception:
            frappe.db.rollback(save_point=savepoint)
            self.name = draft_name
            self.modified = draft.modified
            raise
        finally:
            self.flags.pop("prop_invoice_authorization", None)


def validate_company(doc, method=None):
    if doc.name and doc.name.startswith(DRAFT_PREFIX) and doc.company != COMPANY:
        frappe.throw("The company cannot change on a proprietorship invoice draft.")


def guard_submission(doc, method=None):
    if doc.company != COMPANY:
        return
    is_credit = cint(doc.is_return) or doc.get("custom_type") == "Credit Note"
    expected_prefix = "26-27CR" if is_credit else "26-27Rolex"
    if (
        not (doc.name or "").startswith(expected_prefix)
        or not FINAL_PATTERN.fullmatch(doc.name or "")
        or doc.flags.get("prop_invoice_authorization") is not _AUTHORIZATION
    ):
        frappe.throw("Save this invoice as a draft, then submit the saved draft to assign its final number.")


def guard_rename(doc, method, old, new, merge):
    if FINAL_PATTERN.fullmatch(new or "") or (
        doc.company == COMPANY
        and (old.startswith(DRAFT_PREFIX) or FINAL_PATTERN.fullmatch(old))
    ):
        if merge or doc.flags.get("prop_invoice_authorization") is not _AUTHORIZATION:
            frappe.throw("Proprietorship invoice identifiers are managed by invoice submission.")
