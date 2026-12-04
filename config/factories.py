"""
Helpers that create test data for UroBridge's unit tests.
They are shared by the tests.py file of every app.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from accounts.models import User
from appointments.models import Appointment
from doctors.models import Department, Doctor
from patients.models import Patient
from pharmacy.models import Medicine

PASSWORD = "Test@12345"


def make_user(username, role):
    return User.objects.create_user(username=username, password=PASSWORD, role=role)


def make_patient(name="Test Patient", gender="M", age=30):
    today = timezone.localdate()
    return Patient.objects.create(
        name=name,
        gender=gender,
        date_of_birth=date(today.year - age, 1, 1),
        phone="01700000000",
        address="Dhaka",
    )


def make_doctor(name="Dr. Test", fee="1500.00", department="Urology"):
    dept, _ = Department.objects.get_or_create(name=department)
    return Doctor.objects.create(
        department=dept, name=name, specialization="Urology",
        phone="01800000000", consultation_fee=Decimal(fee),
    )


def make_appointment(patient, doctor, day=None, slot="09:00"):
    return Appointment.objects.create(
        patient=patient, doctor=doctor, appointment_date=day or timezone.localdate(),
        time_slot=slot, reason="Test visit",
    )


def make_medicine(name="Tamsulosin 0.4 mg", stock=100, price="10.00", reorder=20, expiry_days=365):
    return Medicine.objects.create(
        name=name, unit_price=Decimal(price), stock_quantity=stock, reorder_level=reorder,
        expiry_date=timezone.localdate() + timedelta(days=expiry_days),
    )