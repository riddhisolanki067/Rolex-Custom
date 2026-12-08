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

    def test_restricted_users_cannot_read_proprietor_gst_logs(self):
        self.get_value.return_value = guard.COMPANY
        for user in guard.PARTNERSHIP_USERS:
            for log_type in ("e-Invoice Log", "e-Waybill Log"):
                with self.subTest(user=user, log_type=log_type):
                    with self.assertRaises(frappe.PermissionError):
                        guard.has_permission(self.log(log_type, "Purchase Invoice"), "read", user=user)

    def test_restricted_users_keep_partnership_gst_log_access(self):
        self.get_value.return_value = "Rolex India"
        for user in guard.PARTNERSHIP_USERS:
            with self.subTest(user=user):
                self.assertTrue(guard.has_permission(self.log(), "read", user=user))

    def test_other_users_do_not_get_a_gst_log_list_filter(self):
        self.assertEqual(
            guard.get_permission_query_conditions(user=guard.OPERATOR, doctype="e-Invoice Log"), ""
        )

    def test_disallow_proprietor_log_shares_that_reach_restricted_users(self):
        self.get_value.return_value = guard.COMPANY
        for user in guard.PARTNERSHIP_USERS:
            with self.subTest(user=user):
                with self.assertRaises(frappe.PermissionError):
                    guard.guard_share(self.log(), "validate_share", frappe._dict(read=1, everyone=0, user=user))
        with self.assertRaises(frappe.PermissionError):
            guard.guard_share(self.log(), "validate_share", frappe._dict(read=1, everyone=1, user=None))

    def test_preserve_other_shares_and_allow_revocation(self):
        user = next(iter(guard.PARTNERSHIP_USERS))
        self.get_value.return_value = "Rolex India"
        guard.guard_share(self.log(), "validate_share", frappe._dict(read=1, everyone=1, user=None))
        self.get_value.return_value = guard.COMPANY
        guard.guard_share(self.log(), "validate_share", frappe._dict(read=1, everyone=0, user=guard.OPERATOR))
        guard.guard_share(self.log(), "validate_share", frappe._dict(read=0, everyone=0, user=user))
