from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from config.factories import PASSWORD, make_user


class RolePermissionTests(TestCase):
    """FR1: each role can use only the modules it needs."""

    def test_superuser_becomes_admin_and_can_do_everything(self):
        admin = User.objects.create_superuser("boss", "boss@example.com", PASSWORD)
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.can("billing"))
        self.assertTrue(admin.can("pharmacy"))
        self.assertTrue(admin.can("prescribe"))

    def test_doctor_permissions(self):
        doctor = make_user("doc", User.Role.DOCTOR)
        self.assertTrue(doctor.can("prescribe"))
        self.assertTrue(doctor.can("ckd_risk"))
        self.assertFalse(doctor.can("billing"))
        self.assertFalse(doctor.can("pharmacy"))

    def test_pharmacist_permissions(self):
        pharmacist = make_user("pharma", User.Role.PHARMACIST)
        self.assertTrue(pharmacist.can("pharmacy"))
        self.assertFalse(pharmacist.can("billing"))
        self.assertFalse(pharmacist.can("prescribe"))

    def test_accountant_permissions(self):
        accountant = make_user("acc", User.Role.ACCOUNTANT)
        self.assertTrue(accountant.can("billing"))
        self.assertFalse(accountant.can("view_patients"))
        self.assertFalse(accountant.can("lab"))


class AccessControlTests(TestCase):
    """Pages are protected by login and by role."""

    def test_login_is_required(self):
        response = self.client.get(reverse("patient_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_user_without_permission_is_sent_to_dashboard(self):
        make_user("pharma", User.Role.PHARMACIST)
        self.client.login(username="pharma", password=PASSWORD)
        response = self.client.get(reverse("bill_list"), follow=True)
        self.assertRedirects(response, reverse("dashboard"))
        self.assertContains(response, "you do not have permission")

    def test_user_with_permission_can_open_page(self):
        make_user("pharma", User.Role.PHARMACIST)
        self.client.login(username="pharma", password=PASSWORD)
        response = self.client.get(reverse("medicine_list"))
        self.assertEqual(response.status_code, 200)


class PageSmokeTests(TestCase):
    """Every main page opens without a server error."""

    PAGES = [
        "dashboard", "patient_list", "appointment_list", "bill_list", "medicine_list",
        "stock_in_list", "dispense_list", "stock_forecast", "lab_list", "bed_board",
        "admission_list", "symptom_checker", "ckd_risk", "report_center",
    ]

    def test_admin_can_open_every_page(self):
        User.objects.create_superuser("boss", "boss@example.com", PASSWORD)
        self.client.login(username="boss", password=PASSWORD)
        for name in self.PAGES:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_dashboard_opens_for_every_staff_role(self):
        roles = [User.Role.RECEPTIONIST, User.Role.NURSE, User.Role.PHARMACIST,
                 User.Role.LAB_TECH, User.Role.ACCOUNTANT]
        for role in roles:
            with self.subTest(role=role):
                self.client.force_login(make_user(f"user_{role.lower()}", role))
                self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)