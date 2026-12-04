from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone

from appointments.models import Appointment
from billing.models import Bill, Payment
from lab.models import LabReport
from pharmacy.models import Medicine
from wards.models import Admission

from .exports import make_response

REPORTS = [
    {"key": "collection", "title": "Collection report", "perm": "billing", "icon": "cash-stack", "dated": True,
     "desc": "Every payment received, with method and receiver."},
    {"key": "bills", "title": "Bills report", "perm": "billing", "icon": "receipt", "dated": True,
     "desc": "All bills with total, paid and due amounts."},
    {"key": "appointments", "title": "Appointments report", "perm": "view_appointments", "icon": "calendar2-check", "dated": True,
     "desc": "Appointments with doctor, department and status."},
    {"key": "lab", "title": "Lab tests report", "perm": "view_lab", "icon": "clipboard2-pulse", "dated": True,
     "desc": "Tests ordered, their status and charges."},
    {"key": "admissions", "title": "Admissions report", "perm": "view_ipd", "icon": "hospital", "dated": True,
     "desc": "Admissions, discharges, length of stay and bed charge."},
    {"key": "stock", "title": "Pharmacy stock report", "perm": "pharmacy", "icon": "capsule", "dated": False,
     "desc": "Current stock, value, low-stock and expiry status of every medicine."},
]


def _local(dt):
    return timezone.localtime(dt).replace(tzinfo=None) if dt else ""


def _date_range(request):
    today = timezone.localdate()
    try:
        start = date.fromisoformat(request.GET.get("start", ""))
    except ValueError:
        start = today.replace(day=1)
    try:
        end = date.fromisoformat(request.GET.get("end", ""))
    except ValueError:
        end = today
    if start > end:
        start, end = end, start
    return start, end


# ---------------------------------------------------------------- report builders
def _collection(start, end):
    qs = (Payment.objects.filter(paid_at__date__range=(start, end))
          .select_related("bill__patient", "received_by").order_by("paid_at"))
    rows = [[_local(p.paid_at), p.bill.bill_no, p.bill.patient.patient_code, p.bill.patient.name,
             p.get_method_display(), p.amount, p.received_by.username if p.received_by else ""] for p in qs]
    total = sum((p.amount for p in qs), Decimal("0"))
    headers = ["Paid at", "Bill no", "Patient ID", "Patient", "Method", "Amount (Tk)", "Received by"]
    return headers, rows, ["Total", "", "", "", "", total, ""]


def _bills(start, end):
    qs = Bill.objects.filter(created_at__date__range=(start, end)).select_related("patient").order_by("created_at")
    rows, sums = [], [Decimal("0")] * 5
    for b in qs:
        values = [b.subtotal, b.discount, b.total, b.paid, b.due]
        sums = [s + v for s, v in zip(sums, values)]
        rows.append([b.bill_no, _local(b.created_at), b.patient.patient_code, b.patient.name, *values, b.get_status_display()])
    headers = ["Bill no", "Date", "Patient ID", "Patient", "Subtotal (Tk)", "Discount (Tk)",
               "Total (Tk)", "Paid (Tk)", "Due (Tk)", "Status"]
    return headers, rows, ["Total", "", "", "", *sums, ""]


def _appointments(start, end):
    qs = (Appointment.objects.filter(appointment_date__range=(start, end))
          .select_related("patient", "doctor__department").order_by("appointment_date", "time_slot"))
    rows = [[a.appointment_date, a.get_time_slot_display(), a.token_no, a.patient.patient_code, a.patient.name,
             a.doctor.name, a.doctor.department.name, a.reason, a.get_status_display()] for a in qs]
    headers = ["Date", "Time", "Token", "Patient ID", "Patient", "Doctor", "Department", "Problem", "Status"]
    return headers, rows, [f"Total: {len(rows)}", "", "", "", "", "", "", "", ""]


def _lab(start, end):
    qs = (LabReport.objects.filter(ordered_at__date__range=(start, end))
          .select_related("patient", "test", "doctor").order_by("ordered_at"))
    rows = [[r.report_no, _local(r.ordered_at), r.patient.patient_code, r.patient.name, r.test.name,
             r.test.get_category_display(), r.doctor.name if r.doctor else "Self", r.get_status_display(),
             _local(r.completed_at), r.test.price] for r in qs]
    total = sum((r.test.price for r in qs), Decimal("0"))
    headers = ["Report no", "Ordered", "Patient ID", "Patient", "Test", "Category", "Referred by",
               "Status", "Completed", "Price (Tk)"]
    return headers, rows, [f"Total: {len(rows)}", "", "", "", "", "", "", "", "", total]


def _admissions(start, end):
    qs = (Admission.objects.filter(admitted_at__date__range=(start, end))
          .select_related("patient", "bed__ward", "doctor").order_by("admitted_at"))
    rows = [[a.admission_no, a.patient.patient_code, a.patient.name, a.bed.ward.name, a.bed.bed_number,
             a.doctor.name if a.doctor else "", _local(a.admitted_at), _local(a.discharged_at), a.days,
             a.bed_charge, a.get_status_display()] for a in qs]
    total = sum((a.bed_charge for a in qs), Decimal("0"))
    headers = ["Admission no", "Patient ID", "Patient", "Ward", "Bed", "Doctor", "Admitted", "Discharged",
               "Days", "Bed charge (Tk)", "Status"]
    return headers, rows, [f"Total: {len(rows)}", "", "", "", "", "", "", "", "", total, ""]


def _stock(start, end):
    rows, total = [], Decimal("0")
    for m in Medicine.objects.all():
        if m.is_expired:
            status = "Expired"
        elif m.expires_soon:
            status = "Expiring soon"
        elif m.is_low_stock:
            status = "Low stock"
        else:
            status = "OK"
        total += m.stock_value
        rows.append([m.name, m.get_form_display(), m.unit_price, m.stock_quantity, m.reorder_level,
                     m.stock_value, m.expiry_date, status])
    headers = ["Medicine", "Form", "Unit price (Tk)", "Stock", "Reorder level", "Stock value (Tk)", "Expiry", "Status"]
    return headers, rows, ["Total", "", "", "", "", total, "", ""]


BUILDERS = {"collection": _collection, "bills": _bills, "appointments": _appointments,
            "lab": _lab, "admissions": _admissions, "stock": _stock}


# ---------------------------------------------------------------- pages
@login_required
def report_center(request):
    user = request.user
    start, end = _date_range(request)
    allowed = [r for r in REPORTS if user.can(r["perm"])]

    summary = []
    if user.can("billing"):
        collected = Payment.objects.filter(paid_at__date__range=(start, end)).aggregate(s=Sum("amount"))["s"] or 0
        summary.append({"label": "Collection", "value": f"Tk {collected:,.0f}", "icon": "cash-stack", "css": "g-teal"})
    if user.can("view_appointments"):
        n = Appointment.objects.filter(appointment_date__range=(start, end)).exclude(status=Appointment.Status.CANCELLED).count()
        summary.append({"label": "Appointments", "value": n, "icon": "calendar2-check", "css": "g-navy"})
    if user.can("view_lab"):
        n = LabReport.objects.filter(ordered_at__date__range=(start, end)).count()
        summary.append({"label": "Lab tests", "value": n, "icon": "clipboard2-pulse", "css": "g-amber"})
    if user.can("view_ipd"):
        n = Admission.objects.filter(admitted_at__date__range=(start, end)).count()
        summary.append({"label": "Admissions", "value": n, "icon": "hospital", "css": "g-rose"})

    return render(request, "report_center.html", {
        "reports": allowed, "summary": summary,
        "start": start.isoformat(), "end": end.isoformat(),
    })


@login_required
def report_export(request, key):
    report = next((r for r in REPORTS if r["key"] == key), None)
    if report is None:
        raise Http404("Unknown report")
    if not request.user.can(report["perm"]):
        messages.error(request, "Sorry, you do not have permission to download that report.")
        return redirect("report_center")

    start, end = _date_range(request)
    headers, rows, totals = BUILDERS[key](start, end)
    if report["dated"]:
        title = f"{report['title']}: {start:%d %b %Y} to {end:%d %b %Y}"
        filename = f"UroBridge_{key}_{start:%Y%m%d}_{end:%Y%m%d}"
    else:
        today = timezone.localdate()
        title = f"{report['title']} as of {today:%d %b %Y}"
        filename = f"UroBridge_{key}_{today:%Y%m%d}"

    fmt = "csv" if request.GET.get("format") == "csv" else "xlsx"
    return make_response(title, headers, rows, filename, fmt, totals)