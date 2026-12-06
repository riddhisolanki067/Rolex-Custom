"""Submission-time Purchase Invoice numbering for ROLEX-INDIA(PROP)."""

from typing import NamedTuple

import frappe
from frappe.model.naming import getseries
from frappe.model.rename_doc import rename_doc
from frappe.utils import cint, get_datetime, getdate

from rolex_custom.proprietorship_invoice_numbering import COMPANY

DOCTYPE = "Purchase Invoice"
DRAFT_PREFIX = "RPPD-"
_AUTHORIZATION = object()


class Series(NamedTuple):
    key: str
    prefix: str
    seed: int
    ceiling: int | None = None


SERIES = {
    (2026, False): Series("ROLEX-PROP-PINV-26-27", "", 64, 417),
    (2027, False): Series("PINV-Prop-27-28-", "PINV-Prop-27-28-", 0),
    (2026, True): Series("PDN-Prop-26-27-", "PDN-Prop-26-27-", 0),
    (2027, True): Series("PDN-Prop-27-28-", "PDN-Prop-27-28-", 0),
}


def series_for(doc):
    posting_date = getdate(doc.posting_date)
    year = posting_date.year - (posting_date.month < 4)
    series = SERIES.get((year, bool(cint(doc.is_return))))
    if series is None:
        frappe.throw("Proprietorship purchase numbering supports posting dates from 1 April 2026 through 31 March 2028.")
    return series


def lock_counter(series):
    return frappe.db.get_value("Series", series.key, "current", order_by="name", for_update=True)


def initialize_counters():
    """Seed only this company's counters, after checking existing identifiers."""
    for series in SERIES.values():
        current = lock_counter(series)
        if series.prefix:
            matches = frappe.get_all(
                DOCTYPE, filters={"name": ["like", series.prefix + "%"]}, fields=["name", "company"]
            )
        else:
            # An ID outside the reserved window (including 418) is deliberately excluded.
            invoice = frappe.qb.DocType(DOCTYPE)
            names = [str(number) for number in range(series.seed + 1, series.ceiling + 1)]
            matches = frappe.qb.from_(invoice).select(invoice.name, invoice.company).where(
                invoice.name.isin(names)
            ).run(as_dict=True)
        highest = series.seed
        for match in matches:
            suffix = match.name[len(series.prefix):]
            if (
                match.company != COMPANY
                or not match.name.startswith(series.prefix)
                or not suffix.isascii()
                or not suffix.isdecimal()
                or suffix.startswith("0")
            ):
                frappe.throw(f"Purchase Invoice {match.name} conflicts with the {series.key} series.")
            highest = max(highest, int(suffix))
        if current is None and highest == series.seed:
            counters = frappe.qb.DocType("Series")
            frappe.qb.into(counters).columns("name", "current").insert(series.key, series.seed).run()
        elif current is None or current < highest or (series.ceiling is not None and current > series.ceiling):
            frappe.throw(f"The {series.key} counter conflicts with the issued voucher numbers.")


class ProprietorshipPurchaseNumbering:
    def set_new_name(self, force=False, set_name=None, set_child_names=True):
        if self.company == COMPANY:
            set_name = DRAFT_PREFIX + frappe.generate_hash(length=12)
        return super().set_new_name(force=force, set_name=set_name, set_child_names=set_child_names)

    def _save(self, ignore_permissions=None, ignore_version=None):
        if (
            self.company != COMPANY
            or self.docstatus != 1
            or not (self.name or "").startswith(DRAFT_PREFIX)
            or self.is_new()
        ):
            return super()._save(ignore_permissions, ignore_version)

        self.check_permission("write")
        self.check_permission("submit")
        series = series_for(self)
        draft_name = self.name
        try:
            # Lock all proprietor Purchase Invoice submissions in one order.
            # Renaming may update links to another invoice (including a return target).
            first = SERIES[(2026, False)]
            current = lock_counter(first)
            if current is None or current < first.seed:
                frappe.throw(f"The {first.key} counter is not initialized.")
            if series != first:
                current = lock_counter(series)
            if current is None or current < series.seed:
                frappe.throw(f"The {series.key} counter is not initialized.")
            if series.ceiling is not None and current >= series.ceiling:
                frappe.throw("The FY 2026–27 numeric Purchase Invoice series ends at 417. No number was allocated.")

            draft = frappe.get_doc(DOCTYPE, draft_name, for_update=True)
            expected_name = series.prefix + str(current + 1)
            if frappe.db.get_value(DOCTYPE, expected_name, "name", for_update=True):
                frappe.throw(f"Purchase Invoice ID {expected_name} already exists. No number was allocated.")
        except frappe.QueryDeadlockError as exc:
            # The existing Desk/API retry wrapper can safely retry this pre-write conflict.
            exc.prop_invoice_prewrite_conflict = True
            raise

        if draft.company != COMPANY or draft.docstatus != 0:
            frappe.throw("Only a saved proprietorship Purchase Invoice draft can be numbered.")
        if get_datetime(self.modified) != get_datetime(draft.modified):
            frappe.throw("This draft was changed. Reload it before submitting.", frappe.TimestampMismatchError)

        savepoint = "prop_purchase_" + frappe.generate_hash(length=12)
        frappe.db.savepoint(savepoint)
        authorization = (_AUTHORIZATION, series, expected_name)
        try:
            final_name = series.prefix + getseries(series.key, 1)
            if final_name != expected_name:
                frappe.throw("The Purchase Invoice counter changed during allocation.")
            draft.flags.prop_purchase_authorization = authorization
            renamed = rename_doc(doc=draft, new=final_name, force=True, show_alert=False, rebuild_search=False)
            if renamed != final_name:
                frappe.throw("A Purchase Invoice rename hook changed the allocated number.")

            self.name = final_name
            self.modified = frappe.db.get_value(DOCTYPE, final_name, "modified")
            self.flags.prop_purchase_authorization = authorization
            return super()._save(ignore_permissions, ignore_version)
        except frappe.QueryDeadlockError:
            # Request or job error handling owns a full transaction rollback.
            self.name = draft_name
            self.modified = draft.modified
            raise
        except Exception:
            frappe.db.rollback(save_point=savepoint)
            self.name = draft_name
            self.modified = draft.modified
            raise
        finally:
            self.flags.pop("prop_purchase_authorization", None)


def validate_company(doc, method=None):
    if (doc.name or "").startswith(DRAFT_PREFIX) and doc.company != COMPANY:
        frappe.throw("The company cannot change on a proprietorship Purchase Invoice draft.")


def guard_submission(doc, method=None):
    if doc.company == COMPANY:
        expected = (_AUTHORIZATION, series_for(doc), doc.name)
        if doc.flags.get("prop_purchase_authorization") != expected:
            frappe.throw("Save this Purchase Invoice as a draft, then submit it to assign its final number.")


def guard_rename(doc, method, old, new, merge):
    authorization = doc.flags.get("prop_purchase_authorization")
    if doc.company == COMPANY and (
        merge
        or not old.startswith(DRAFT_PREFIX)
        or not authorization
        or authorization[0] is not _AUTHORIZATION
        or authorization[2] != new
    ):
        frappe.throw("Proprietorship Purchase Invoice identifiers are managed by submission.")


def protect_issued_number(doc, method=None):
    if doc.company != COMPANY:
        return
    if not doc.name.startswith(DRAFT_PREFIX) or doc.docstatus != 0:
        frappe.throw("An issued proprietorship Purchase Invoice number must be retained. Keep the cancelled document.")
    # Draft IDs do not use a naming series. Suppress Frappe's native
    # deletion-time reversion of the series copied from the purchase form.
    doc.naming_series = None
