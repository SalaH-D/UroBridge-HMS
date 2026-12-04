from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone

from appointments.models import Appointment, Prescription
from billing.models import Bill, Payment
from doctors.models import Department, Doctor, Staff
from patients.models import Patient
from pharmacy.models import DispenseItem, Medicine
from pharmacy.forecast import forecast_all


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


@login_required
def dashboard(request):
    user = request.user
    today = timezone.localdate()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]   # last 7 days, oldest first
    start = days[0]
    alerts = []

    # ---------- Appointments per day (everyone) ----------
    active_appts = Appointment.objects.exclude(status=Appointment.Status.CANCELLED)
    appt_counts = dict(
        active_appts.filter(appointment_date__range=(start, today))
        .order_by()
        .values_list("appointment_date")
        .annotate(c=Count("id"))
    )
    chart = {
        "labels": [d.strftime("%d %b") for d in days],
        "appointments": [appt_counts.get(d, 0) for d in days],
    }

    context = {
        "total_patients": Patient.objects.count(),
        "total_doctors": Doctor.objects.count(),
        "total_staff": Staff.objects.count(),
        "today_appointments": active_appts.filter(appointment_date=today).count(),
        "recent_patients": Patient.objects.order_by("-created_at")[:5],
        "departments": Department.objects.annotate(doctor_count=Count("doctors")).order_by("name"),
    }

    # ---------- Doctor: own appointments today ----------
    if user.is_doctor:
        mine = active_appts.filter(appointment_date=today, doctor=user.doctor_profile)
        waiting = mine.filter(status=Appointment.Status.BOOKED).count()
        alerts.append({
            "color": "success", "icon": "calendar2-heart",
            "title": "Your patients today",
            "text": f"{_plural(mine.count(), 'appointment')}, {waiting} still waiting.",
            "url": reverse("appointment_list") + f"?date={today:%Y-%m-%d}",
        })

    # ---------- Billing data ----------
    if user.can("billing"):
        revenue = dict(
            Payment.objects.filter(paid_at__date__range=(start, today))
            .annotate(day=TruncDate("paid_at"))
            .order_by("day")
            .values_list("day")
            .annotate(s=Sum("amount"))
        )
        chart["revenue"] = [float(revenue.get(d, 0)) for d in days]

        method_names = dict(Payment.Method.choices)
        methods = Payment.objects.order_by().values_list("method").annotate(s=Sum("amount")).order_by("-s")
        chart["methods"] = {
            "labels": [method_names.get(m, m) for m, _ in methods],
            "values": [float(s) for _, s in methods],
        }
        context["today_collection"] = (
            Payment.objects.filter(paid_at__date=today).aggregate(s=Sum("amount"))["s"] or Decimal("0")
        )

        unpaid = list(Bill.objects.exclude(status=Bill.Status.PAID))
        if unpaid:
            due = sum((b.due for b in unpaid), Decimal("0"))
            alerts.append({
                "color": "warning", "icon": "receipt",
                "title": "Unpaid bills",
                "text": f"{_plural(len(unpaid), 'bill')} with Tk {due:,.0f} due.",
                "url": reverse("bill_list") + "?status=UNPAID",
            })

    # ---------- Pharmacy data ----------
    if user.can("pharmacy"):
        low = list(Medicine.objects.filter(stock_quantity__lte=F("reorder_level")))
        if low:
            names = ", ".join(m.name for m in low[:2]) + (" ..." if len(low) > 2 else "")
            alerts.append({
                "color": "danger", "icon": "box-seam",
                "title": "Low stock",
                "text": f"{_plural(len(low), 'medicine')}: {names}",
                "url": reverse("medicine_list") + "?filter=low",
            })
        expiring = Medicine.objects.filter(expiry_date__range=(today, today + timedelta(days=30))).count()
        if expiring:
            alerts.append({
                "color": "warning", "icon": "hourglass-split",
                "title": "Expiring soon",
                "text": f"{_plural(expiring, 'medicine')} expire within 30 days.",
                "url": reverse("medicine_list") + "?filter=expiring",
            })
        expired = Medicine.objects.filter(expiry_date__lt=today).count()
        if expired:
            alerts.append({
                "color": "dark", "icon": "exclamation-octagon",
                "title": "Expired",
                "text": f"{_plural(expired, 'medicine')} expired. Remove from shelf.",
                "url": reverse("medicine_list") + "?filter=expired",
            })
        pending = Prescription.objects.filter(dispenses__isnull=True).count()
        if pending:
            alerts.append({
                "color": "primary", "icon": "bag-plus",
                "title": "Waiting at pharmacy",
                "text": f"{_plural(pending, 'prescription')} not dispensed yet.",
                "url": reverse("dispense_list"),
            })

        top = (
            DispenseItem.objects.values_list("medicine__name")
            .annotate(q=Sum("quantity"))
            .order_by("-q")[:5]
        )
        chart["top_meds"] = {"labels": [n for n, _ in top], "values": [q for _, q in top]}

    context["alerts"] = alerts
    context["chart"] = chart
    return render(request, "dashboard.html", context)