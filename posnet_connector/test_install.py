import frappe
from frappe.tests import IntegrationTestCase


class TestInstall(IntegrationTestCase):
	def test_the_app_is_installed_after_the_apps_it_needs(self):
		apps = frappe.get_installed_apps()
		self.assertIn("posnet_connector", apps)
		for required in ("erpnext", "polish_payments"):
			with self.subTest(required=required):
				self.assertLess(apps.index(required), apps.index("posnet_connector"))
