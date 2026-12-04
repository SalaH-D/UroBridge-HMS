from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from config.factories import PASSWORD, make_patient, make_user


class PatientModelTests(TestCase):
    """FR2: patient registration with an automatic Patient ID."""

    def test_patient_code_is_generated(self):
        patient = make_patient()
        self.assertRegex(patient.patient_code, r"^PAT-\d{5}$")
        self.assertEqual(patient.patient_code, f"PAT-{patient.pk:05d}")

    def test_every_patient_gets_a_different_code(self):
        first = make_patient("Ujjol Khan")
        second = make_patient("Rahim Uddin")
        self.assertNotEqual(first.patient_code, second.patient_code)

    def test_age_is_calculated_from_date_of_birth(self):
        self.assertEqual(make_patient(age=45).age, 45)


class PatientPageTests(TestCase):
    def setUp(self):
        make_user("reception", User.Role.RECEPTIONIST)
        self.client.login(username="reception", password=PASSWORD)

    def test_search_by_name(self):
        make_patient("Ujjol Khan")
        make_patient("Rahim Uddin")
        response = self.client.get(reverse("patient_list"), {"q": "Ujjol"})
        self.assertContains(response, "Ujjol Khan")
        self.assertNotContains(response, "Rahim Uddin")

    def test_patient_profile_opens(self):
        patient = make_patient("Ujjol Khan")
        response = self.client.get(reverse("patient_detail", args=[patient.pk]))
        self.assertContains(response, patient.patient_code)