from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from billing.forms import DiscountForm, PaymentForm
from billing.models import Bill, BillItem, Payment
from config.factories import PASSWORD, make_appointment, make_doctor, make_patient, make_user


class BillCalculationTests(TestCase):
    """FR9: totals, discount, payments and bill status."""

    def setUp(self):
        self.bill = Bill.objects.create(patient=make_patient())
        BillItem.objects.create(bill=self.bill, description="Consultation fee", amount=Decimal("1500"))
        BillItem.objects.create(bill=self.bill, description="USG of KUB region", amount=Decimal("1500"))

    def test_bill_number_is_generated(self):
        self.assertEqual(self.bill.bill_no, f"BILL-{self.bill.pk:05d}")

    def test_total_after_discount(self):
        self.bill.discount = Decimal("200")
        self.bill.save()
        self.assertEqual(self.bill.subtotal, Decimal("3000"))
        self.assertEqual(self.bill.total, Decimal("2800"))
        self.assertEqual(self.bill.due, Decimal("2800"))

    def test_status_moves_from_unpaid_to_partial_to_paid(self):
        self.bill.refresh_status()
        self.assertEqual(self.bill.status, Bill.Status.UNPAID)

        Payment.objects.create(bill=self.bill, amount=Decimal("2000"), method=Payment.Method.BKASH)
        self.bill.refresh_status()
        self.assertEqual(self.bill.status, Bill.Status.PARTIAL)
        self.assertEqual(self.bill.due, Decimal("1000"))

        Payment.objects.create(bill=self.bill, amount=Decimal("1000"), method=Payment.Method.CASH)
        self.bill.refresh_status()
        self.assertEqual(self.bill.status, Bill.Status.PAID)
        self.assertEqual(self.bill.due, Decimal("0"))

    def test_payment_cannot_be_more_than_due(self):
        form = PaymentForm(data={"amount": "5000", "method": "CASH"}, bill=self.bill)
        self.assertFalse(form.is_valid())
        self.assertIn("amount", form.errors)

    def test_discount_cannot_be_more_than_subtotal(self):
        form = DiscountForm(data={"discount": "5000"}, bill=self.bill)
        self.assertFalse(form.is_valid())


class BillFromAppointmentTests(TestCase):
    """A bill made from an appointment gets the doctor's fee automatically."""

    def setUp(self):
        make_user("acc", User.Role.ACCOUNTANT)
        self.client.login(username="acc", password=PASSWORD)
        self.appt = make_appointment(make_patient(), make_doctor(fee="1500.00"))
        self.url = reverse("bill_from_appointment", args=[self.appt.pk])

    def test_consultation_fee_is_added(self):
        response = self.client.post(self.url)
        bill = Bill.objects.get(appointment=self.appt)
        self.assertRedirects(response, reverse("bill_detail", args=[bill.pk]))
        self.assertEqual(bill.items.count(), 1)
        self.assertEqual(bill.subtotal, Decimal("1500.00"))

    def test_second_click_does_not_make_a_second_bill(self):
        self.client.post(self.url)
        self.client.post(self.url)
        self.assertEqual(Bill.objects.filter(appointment=self.appt).count(), 1)
        self.assertEqual(Bill.objects.get(appointment=self.appt).items.count(), 1)