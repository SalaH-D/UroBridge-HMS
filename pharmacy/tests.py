from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from appointments.models import Prescription
from billing.models import Bill
from config.factories import (PASSWORD, make_appointment, make_doctor, make_medicine,
                              make_patient, make_user)
from pharmacy.forecast import exponential_smoothing, forecast_all
from pharmacy.models import Dispense, DispenseItem
from pharmacy.views import match_medicine, suggest_quantity


class MedicineModelTests(TestCase):
    """FR7: low-stock and expiry alerts."""

    def test_low_stock(self):
        self.assertTrue(make_medicine("A", stock=15, reorder=30).is_low_stock)
        self.assertFalse(make_medicine("B", stock=100, reorder=30).is_low_stock)

    def test_expiry_flags(self):
        expired = make_medicine("Old stock", expiry_days=-1)
        soon = make_medicine("Expiring", expiry_days=10)
        fine = make_medicine("Fresh", expiry_days=200)
        self.assertTrue(expired.is_expired)
        self.assertFalse(expired.expires_soon)
        self.assertTrue(soon.expires_soon)
        self.assertFalse(soon.is_expired)
        self.assertFalse(fine.expires_soon)

    def test_stock_value(self):
        self.assertEqual(make_medicine(stock=50, price="12.00").stock_value, Decimal("600.00"))


class DispenseHelperTests(TestCase):
    """Matching the doctor's text to stock, and working out the quantity."""

    def test_suggest_quantity(self):
        self.assertEqual(suggest_quantity("1+0+1", "30 days"), 60)
        self.assertEqual(suggest_quantity("0+0+1", "2 weeks"), 14)
        self.assertEqual(suggest_quantity("1+1+1", "1 month"), 90)
        self.assertEqual(suggest_quantity("1/2+0+1/2", "10 days"), 10)
        self.assertIsNone(suggest_quantity("as needed", "5 days"))

    def test_match_medicine_ignores_tab_and_cap(self):
        med = make_medicine("Tamsulosin 0.4 mg")
        self.assertEqual(match_medicine("Cap. Tamsulosin 0.4 mg"), med)
        self.assertEqual(match_medicine("Tab Tamsulosin"), med)
        self.assertIsNone(match_medicine("Insulin"))


class DispenseTests(TestCase):
    """Dispensing lowers stock and adds the cost to the patient's bill."""

    def setUp(self):
        make_user("pharma", User.Role.PHARMACIST)
        self.client.login(username="pharma", password=PASSWORD)
        self.appt = make_appointment(make_patient(), make_doctor(fee="1500.00"))
        self.rx = Prescription.objects.create(appointment=self.appt, diagnosis="BPH")
        self.med = make_medicine("Tamsulosin 0.4 mg", stock=100, price="10.00")
        self.url = reverse("dispense_create", args=[self.rx.pk])

    def dispense(self, quantity):
        return self.client.post(self.url, {
            "form-TOTAL_FORMS": "1", "form-INITIAL_FORMS": "0",
            "form-MIN_NUM_FORMS": "0", "form-MAX_NUM_FORMS": "1000",
            "form-0-medicine": self.med.pk, "form-0-quantity": quantity,
        })

    def test_dispense_lowers_stock_and_bills_patient(self):
        response = self.dispense(30)
        self.assertRedirects(response, reverse("dispense_list"))
        self.med.refresh_from_db()
        self.assertEqual(self.med.stock_quantity, 70)
        bill = Bill.objects.get(appointment=self.appt)
        self.assertEqual(bill.subtotal, Decimal("1800.00"))  # 1500 fee + 30 x Tk 10
        self.assertEqual(DispenseItem.objects.get().quantity, 30)

    def test_cannot_dispense_more_than_stock(self):
        response = self.dispense(500)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Only 100 in stock")
        self.med.refresh_from_db()
        self.assertEqual(self.med.stock_quantity, 100)
        self.assertFalse(Dispense.objects.exists())


class StockForecastTests(TestCase):
    """Smart feature 3: exponential smoothing stock forecast."""

    def setUp(self):
        self.patient = make_patient()

    def dispense_today(self, med, quantity):
        dispense = Dispense.objects.create(patient=self.patient)
        DispenseItem.objects.create(dispense=dispense, medicine=med, quantity=quantity, unit_price=med.unit_price)

    def row(self, med):
        return next(r for r in forecast_all() if r["med"].pk == med.pk)

    def test_exponential_smoothing(self):
        self.assertEqual(exponential_smoothing([5] * 10), 5)
        self.assertAlmostEqual(exponential_smoothing([0, 10]), 3.0)
        self.assertAlmostEqual(exponential_smoothing([0, 10, 10]), 5.1)

    def test_medicine_without_use(self):
        self.assertEqual(self.row(make_medicine("A", stock=50))["status"], "NO_USAGE")
        self.assertEqual(self.row(make_medicine("B", stock=0))["status"], "OUT")

    def test_fast_moving_medicine_is_critical(self):
        med = make_medicine("Tacrolimus 1 mg", stock=100, price="60.00")
        self.dispense_today(med, 60)
        row = self.row(med)
        # Forecast use = 0.3 x 60 = 18 a day, so 100 units last 5 days.
        self.assertAlmostEqual(row["demand"], 18.0)
        self.assertEqual(row["days_left"], 5)
        self.assertEqual(row["status"], "CRITICAL")
        # Order for 40 days (30 cover + 7 lead time + 3 safety): 18 x 40 - 100 = 620
        self.assertEqual(row["suggested"], 620)
        self.assertEqual(row["order_value"], Decimal("37200"))

    def test_well_stocked_medicine_is_ok(self):
        med = make_medicine("Paracetamol 500 mg", stock=1000, price="1.20")
        self.dispense_today(med, 60)
        self.assertEqual(self.row(med)["status"], "OK")  # about 55 days of stock