from io import BytesIO

from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from accounts.models import User
from config.factories import make_medicine, make_user
from reports.exports import XLSX_TYPE


class ReportExportTests(TestCase):
    """FR10: reports can be downloaded as Excel or CSV by the right roles."""

    def setUp(self):
        make_medicine("Tamsulosin 0.4 mg")
        self.stock_url = reverse("report_export", args=["stock"])

    def login(self, role):
        self.client.force_login(make_user(role.lower(), role))

    def test_stock_report_as_excel(self):
        self.login(User.Role.PHARMACIST)
        response = self.client.get(self.stock_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], XLSX_TYPE)
        self.assertIn("attachment", response["Content-Disposition"])
        sheet = load_workbook(BytesIO(response.content)).active
        self.assertEqual(sheet["A4"].value, "Medicine")
        self.assertEqual(sheet["A5"].value, "Tamsulosin 0.4 mg")

    def test_stock_report_as_csv(self):
        self.login(User.Role.PHARMACIST)
        response = self.client.get(self.stock_url, {"format": "csv"})
        self.assertTrue(response["Content-Type"].startswith("text/csv"))
        self.assertIn("Tamsulosin 0.4 mg", response.content.decode("utf-8-sig"))

    def test_role_cannot_download_other_reports(self):
        self.login(User.Role.PHARMACIST)
        response = self.client.get(reverse("report_export", args=["collection"]))
        self.assertRedirects(response, reverse("report_center"))

    def test_unknown_report_gives_404(self):
        self.login(User.Role.PHARMACIST)
        response = self.client.get(reverse("report_export", args=["salary"]))
        self.assertEqual(response.status_code, 404)

    def test_report_page_shows_only_allowed_reports(self):
        self.login(User.Role.ACCOUNTANT)
        response = self.client.get(reverse("report_center"))
        self.assertContains(response, "Collection report")
        self.assertContains(response, "Bills report")
        self.assertNotContains(response, "Pharmacy stock report")