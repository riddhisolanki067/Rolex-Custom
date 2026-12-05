"""Isolated tests for the numbering module's submission control flow."""

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime
import importlib.util
from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys
import unittest
from unittest.mock import patch


class Flags(dict):
    __setattr__ = dict.__setitem__


@contextmanager
def load_module(frappe):
    naming = ModuleType("frappe.model.naming")
    naming.getseries = frappe.getseries
    renaming = ModuleType("frappe.model.rename_doc")
    renaming.rename_doc = frappe.rename_doc
    utils = ModuleType("frappe.utils")
    utils.getdate = lambda value: datetime.fromisoformat(value).date()
    utils.get_datetime = datetime.fromisoformat
    utils.cint = int
    modules = {"frappe": frappe, "frappe.model.naming": naming, "frappe.utils": utils}
    path = Path(__file__).with_name("proprietorship_invoice_numbering.py")
    spec = importlib.util.spec_from_file_location("numbering_under_test", path)
    module = importlib.util.module_from_spec(spec)
    modules["frappe.model.rename_doc"] = renaming
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
        yield module


class FakeFrappe(ModuleType):
    def __init__(self):
        super().__init__("frappe")
        self.db = self
        self.rows = {}
        self.counters = {"26-27Rolex": 72, "26-27CR": 2}
        self.savepoints = {}
        self.TimestampMismatchError = ValueError
        self.QueryDeadlockError = type("QueryDeadlockError", (Exception,), {})

    def generate_hash(self, length):
        return "x" * length

    def throw(self, message, exception=ValueError):
        raise exception(message)

    def get_value(self, doctype, name, field, **kwargs):
        if doctype == "Series":
            return self.counters.get(name)
        return getattr(self.rows[name], field)

    def get_doc(self, doctype, name, **kwargs):
        return deepcopy(self.rows[name])

    def getseries(self, prefix, digits):
        self.counters[prefix] += 1
        return str(self.counters[prefix]).zfill(digits)

    def rename_doc(self, doc, new, **kwargs):
        self.module.guard_rename(doc, "before_rename", doc.name, new, False)
        if new in self.rows:
            raise ValueError("duplicate")
        self.rows[new] = self.rows.pop(doc.name)
        self.rows[new].name = new
        return new

    def savepoint(self, name):
        self.savepoints[name] = deepcopy(self.rows), self.counters.copy()

    def rollback(self, save_point):
        self.rows, self.counters = self.savepoints.pop(save_point)


class BaseInvoice:
    def set_new_name(self, force=False, set_name=None, set_child_names=True):
        self.name = set_name or self.name

    def _save(self, *args):
        if self.company == self.runtime.module.COMPANY and self.docstatus == 1:
            self.runtime.module.guard_submission(self)
            if self.fail:
                raise ValueError("injected posting failure")
            self.runtime.rows[self.name].docstatus = 1
        return self

    def check_permission(self, perm):
        if not self.allowed:
            raise PermissionError(perm)

    def is_new(self):
        return False

    def get(self, field):
        return getattr(self, field, None)


class TestProprietorshipNumbering(unittest.TestCase):
    def setUp(self):
        self.runtime = FakeFrappe()
        context = load_module(self.runtime)
        self.module = context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        self.runtime.module = self.module
        self.invoice_class = type("Invoice", (self.module.ProprietorshipInvoiceNumbering, BaseInvoice), {})

    def draft(self, identifier, **fields):
        invoice = self.invoice_class()
        invoice.__dict__.update(
            runtime=self.runtime, company=self.module.COMPANY,
            name=self.module.DRAFT_PREFIX + identifier, modified="2026-12-05 10:00:00",
            posting_date="2026-12-05", is_return=0, docstatus=1, flags=Flags(),
            fail=False, allowed=True,
        )
        invoice.__dict__.update(fields)
        self.runtime.rows[invoice.name] = SimpleNamespace(
            name=invoice.name, company=invoice.company, docstatus=0,
            modified=invoice.modified, flags=Flags(),
        )
        return invoice

    def test_out_of_order_drafts_deletion_and_returns(self):
        first, second, deleted = (self.draft(key) for key in ("A", "B", "D"))
        del self.runtime.rows[deleted.name]
        self.assertEqual(second._save().name, "26-27Rolex73")
        self.assertEqual(first._save().name, "26-27Rolex74")
        self.assertEqual(self.draft("R", is_return=1)._save().name, "26-27CR3")
        self.assertEqual(self.draft("C", custom_type="Credit Note")._save().name, "26-27CR4")
        self.assertEqual(self.runtime.counters["26-27Rolex"], 74)

    def test_draft_id_fits_gst_limit_and_amendments_get_new_numbers(self):
        original = self.draft("O")._save()
        self.runtime.rows[original.name].docstatus = 2
        amendment = self.draft("M", amended_from=original.name)
        amendment.set_new_name()
        self.assertRegex(amendment.name, r"^[A-Za-z0-9-]{16}$")
        self.runtime.rows[amendment.name] = SimpleNamespace(
            name=amendment.name, company=amendment.company, docstatus=0,
            modified=amendment.modified, flags=Flags(),
        )
        self.assertEqual(amendment._save().name, "26-27Rolex74")
        self.assertEqual(amendment.amended_from, "26-27Rolex73")
        self.assertEqual(self.runtime.rows[original.name].docstatus, 2)

    def test_rollback_retry_and_duplicate_request(self):
        invoice = self.draft("F", fail=True)
        draft_name = invoice.name
        with self.assertRaisesRegex(ValueError, "posting failure"):
            invoice._save()
        self.assertIn(draft_name, self.runtime.rows)
        self.assertEqual(self.runtime.counters["26-27Rolex"], 72)
        invoice.fail = False
        self.assertEqual(invoice._save().name, "26-27Rolex73")
        invoice.name = draft_name
        with self.assertRaises(KeyError):
            invoice._save()
        self.assertEqual(self.runtime.counters["26-27Rolex"], 73)

    def test_denied_and_out_of_year_leave_counter_untouched(self):
        with self.assertRaises(PermissionError):
            self.draft("U", allowed=False)._save()
        with self.assertRaisesRegex(ValueError, "FY 2026"):
            self.draft("Y", posting_date="2027-04-01")._save()
        self.assertEqual(self.runtime.counters["26-27Rolex"], 72)

    def test_partnership_and_direct_submission_guard(self):
        partner = self.draft("P", company="Rolex India", name="26-27RP3302")
        self.assertEqual(partner._save().name, "26-27RP3302")
        direct = self.draft("X", name="26-27Rolex73")
        direct.flags.prop_invoice_authorization = True
        with self.assertRaisesRegex(ValueError, "saved draft"):
            direct._save()
        self.assertEqual(self.runtime.counters["26-27Rolex"], 72)


if __name__ == "__main__":
    unittest.main()
