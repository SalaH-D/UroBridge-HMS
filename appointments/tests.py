from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from appointments.forms import AppointmentForm
from appointments.models import Appointment
from config.factories import make_appointment, make_doctor, make_patient


class TokenNumberTests(TestCase):
    """FR3: each doctor gets token numbers 1, 2, 3 ... for each day."""

    def setUp(self):
        self.patient = make_patient()
        self.doctor = make_doctor("Dr. One")
        self.today = timezone.localdate()

    def test_tokens_increase_for_same_doctor_same_day(self):
        tokens = [make_appointment(self.patient, self.doctor, slot=s).token_no for s in ("09:00", "09:30", "10:00")]
        self.assertEqual(tokens, [1, 2, 3])

    def test_each_doctor_has_own_tokens(self):
        make_appointment(self.patient, self.doctor, slot="09:00")
        other = make_appointment(self.patient, make_doctor("Dr. Two"), slot="09:00")
        self.assertEqual(other.token_no, 1)

    def test_tokens_restart_on_a_new_day(self):
        make_appointment(self.patient, self.doctor)
        tomorrow = make_appointment(self.patient, self.doctor, day=self.today + timedelta(days=1))
        self.assertEqual(tomorrow.token_no, 1)

    def test_token_does_not_change_when_saved_again(self):
        appt = make_appointment(self.patient, self.doctor)
        appt.status = Appointment.Status.COMPLETED
        appt.save()
        appt.refresh_from_db()
        self.assertEqual(appt.token_no, 1)


class AppointmentFormTests(TestCase):
    """Booking rules: no double booking and no dates in the past."""

    def setUp(self):
        self.patient = make_patient()
        self.doctor = make_doctor()
        self.today = timezone.localdate()

    def form(self, **changes):
        data = {
            "patient": self.patient.pk, "doctor": self.doctor.pk,
            "appointment_date": self.today.isoformat(), "time_slot": "09:00", "reason": "Flank pain",
        }
        data.update(changes)
        return AppointmentForm(data=data)

    def test_valid_booking(self):
        form = self.form()
        self.assertTrue(form.is_valid(), form.errors)

    def test_same_slot_cannot_be_booked_twice(self):
        make_appointment(self.patient, self.doctor, slot="09:00")
        form = self.form()
        self.assertFalse(form.is_valid())
        self.assertIn("time_slot", form.errors)

    def test_cancelled_slot_can_be_booked_again(self):
        appt = make_appointment(self.patient, self.doctor, slot="09:00")
        appt.status = Appointment.Status.CANCELLED
        appt.save()
        self.assertTrue(self.form().is_valid())

    def test_past_date_is_rejected(self):
        form = self.form(appointment_date=(self.today - timedelta(days=1)).isoformat())
        self.assertFalse(form.is_valid())
        self.assertIn("appointment_date", form.errors)