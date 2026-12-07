from unittest import TestCase
from unittest.mock import Mock, patch

import frappe

from rolex_custom import proprietorship_gst_logs as guard


class TestProprietorshipGSTLogs(TestCase):
    def setUp(self):
        self.get_value = self.enterContext(patch.object(guard.frappe, "db", new=Mock())).get_value

    def log(self, log_type="e-Invoice Log", reference_type="Sales Invoice", reference="invoice"):
        return frappe._dict(
            doctype=log_type, name="log", reference_doctype=reference_type, reference_name=reference
        )

    def test_other_users_and_read_permission_keep_native_behavior(self):
        doc = self.log()
        self.assertTrue(guard.has_permission(doc, "delete", user="another@example.com"))
        self.assertTrue(guard.has_permission(doc, "read", user=guard.OPERATOR))
        self.get_value.assert_not_called()

    def test_proprietor_reference_preserves_native_write_permission(self):
        doc = self.log("e-Waybill Log", "Purchase Invoice")
        self.get_value.side_effect = [guard.COMPANY, ("Purchase Invoice", "invoice")]
        self.assertTrue(guard.has_permission(doc, "write", user=guard.OPERATOR))

    def test_partnership_reference_denies_delete(self):
        self.get_value.return_value = "Rolex India"
        self.assertFalse(guard.has_permission(self.log(), "delete", user=guard.OPERATOR))

    def test_saved_log_reference_is_checked_independently(self):
        self.get_value.side_effect = [guard.COMPANY, ("Sales Invoice", "older-invoice"), "Rolex India"]
        self.assertFalse(guard.log_change_is_allowed(self.log()))

    def test_unknown_or_dangling_reference_is_denied(self):
        self.assertFalse(guard.log_change_is_allowed(self.log(reference_type="Customer")))
        self.get_value.assert_not_called()
        self.get_value.return_value = None
        self.assertFalse(guard.log_change_is_allowed(self.log()))

    def test_native_ignore_permissions_writes_still_have_to_pass_the_guard(self):
        self.get_value.return_value = "Rolex India"
        with patch.object(guard.frappe, "session", frappe._dict(user=guard.OPERATOR)):
            with self.assertRaises(frappe.PermissionError):
                guard.guard_change(self.log(), "before_change")
