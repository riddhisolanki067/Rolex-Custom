app_name = "rolex_custom"
app_title = "Rolex Custom"
app_publisher = "q"
app_description = "q"
app_email = "q@gmail.com"
app_license = "mit"

boot_session = "rolex_custom.ewaybill.ewaybill_override.boot_session"

# Keep the database-defined Tally ledger routed to the uniquely named,
# app-owned outstanding report. The update is idempotent.
after_migrate = "rolex_custom.migrate.after_migrate"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "rolex_custom",
# 		"logo": "/assets/rolex_custom/logo.png",
# 		"title": "Rolex Custom",
# 		"route": "/rolex_custom",
# 		"has_permission": "rolex_custom.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/rolex_custom/css/rolex_custom.css"
app_include_js = ["general_ledger_outstanding.bundle.js"]

# include js, css files in header of web template
# web_include_css = "/assets/rolex_custom/css/rolex_custom.css"
# web_include_js = "/assets/rolex_custom/js/rolex_custom.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "rolex_custom/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {"GSTR-1" : "public/js/GSTR.js", "Sales Invoice": "public/js/sales_invoice.js", "Subcontracting Receipt": "public/js/subcontracting_receipt.js"}
doctype_js["Stock Entry"] = "public/js/manufacture_weight_review.js"
_proprietor_invoice_series_js = "public/js/proprietorship_invoice_series.js"
doctype_js["Sales Invoice"] = [doctype_js["Sales Invoice"], _proprietor_invoice_series_js]
doctype_js["Purchase Invoice"] = _proprietor_invoice_series_js

# Exclude DC-closed Job DCs from India Compliance's "Fetch Original Document
# Reference" on Subcontracting Receipt (wraps IC's method, post-filters its result).
override_whitelisted_methods = {
	"india_compliance.gst_india.overrides.subcontracting_transaction.get_relevant_references": "rolex_custom.overrides.subcontracting_transaction.get_relevant_references",
}

# Populate GST fields on sales Payment Entries server-side so India Compliance's
# async client-side fetch can't dirty the form right after Save.
doc_events = {
	"Stock Entry": {
		"before_submit": "rolex_custom.manufacture_weight_review.validate_bright_bar_submission",
	},
	"Payment Entry": {
		"validate": "rolex_custom.overrides.payment_entry.set_sales_gst_details",
	},
	# Stamp custom_dc_closed on the source Job DC for ticked reference rows.
	"Subcontracting Receipt": {
		"on_submit": "rolex_custom.overrides.subcontracting_receipt.on_submit",
	},
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "rolex_custom/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "rolex_custom.utils.jinja_methods",
# 	"filters": "rolex_custom.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "rolex_custom.install.before_install"
# after_install = "rolex_custom.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "rolex_custom.uninstall.before_uninstall"
# after_uninstall = "rolex_custom.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "rolex_custom.utils.before_app_install"
# after_app_install = "rolex_custom.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "rolex_custom.utils.before_app_uninstall"
# after_app_uninstall = "rolex_custom.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "rolex_custom.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"rolex_custom.tasks.all"
# 	],
# 	"daily": [
# 		"rolex_custom.tasks.daily"
# 	],
# 	"hourly": [
# 		"rolex_custom.tasks.hourly"
# 	],
# 	"weekly": [
# 		"rolex_custom.tasks.weekly"
# 	],
# 	"monthly": [
# 		"rolex_custom.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "rolex_custom.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "rolex_custom.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "rolex_custom.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["rolex_custom.utils.before_request"]
# after_request = ["rolex_custom.utils.after_request"]

# Job Events
# ----------
# before_job = ["rolex_custom.utils.before_job"]
# after_job = ["rolex_custom.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"rolex_custom.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []


# FY 2026–27 proprietorship numbering. The mixin passes other companies through.
extend_doctype_class = {
    "Sales Invoice": ["rolex_custom.proprietorship_invoice_numbering.ProprietorshipInvoiceNumbering"],
}

doc_events.setdefault("Sales Invoice", {}).update({
    "validate": "rolex_custom.proprietorship_invoice_numbering.validate_company",
    "before_submit": "rolex_custom.proprietorship_invoice_numbering.guard_submission",
    "before_rename": "rolex_custom.proprietorship_invoice_numbering.guard_rename",
})

# Retry a pre-write numbering conflict only at the standard submission RPC boundaries.
override_whitelisted_methods.update({
    "frappe.desk.form.save.savedocs": "rolex_custom.proprietorship_invoice_rpc.savedocs",
    "frappe.client.submit": "rolex_custom.proprietorship_invoice_rpc.submit",
})


extend_doctype_class["Purchase Invoice"] = [
    "rolex_custom.proprietorship_purchase_numbering.ProprietorshipPurchaseNumbering",
]
doc_events.setdefault("Purchase Invoice", {}).update({
    "validate": "rolex_custom.proprietorship_purchase_numbering.validate_company",
    "before_submit": "rolex_custom.proprietorship_purchase_numbering.guard_submission",
    "before_rename": "rolex_custom.proprietorship_purchase_numbering.guard_rename",
    "on_trash": "rolex_custom.proprietorship_purchase_numbering.protect_issued_number",
})


# Apply targeted proprietor and partnership user rules to GST logs.
has_permission = {
    "e-Invoice Log": "rolex_custom.proprietorship_gst_logs.has_permission",
    "e-Waybill Log": "rolex_custom.proprietorship_gst_logs.has_permission",
}
permission_query_conditions = dict.fromkeys(
    has_permission, "rolex_custom.proprietorship_gst_logs.get_permission_query_conditions"
)
for _gst_log_doctype in has_permission:
    doc_events.setdefault(_gst_log_doctype, {}).update({
        "before_save": "rolex_custom.proprietorship_gst_logs.guard_change",
        "before_change": "rolex_custom.proprietorship_gst_logs.guard_change",
        "on_trash": "rolex_custom.proprietorship_gst_logs.guard_change",
        "validate_share": "rolex_custom.proprietorship_gst_logs.guard_share",
    })
