from datetime import datetime, time
from decimal import Decimal

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from accounts.decorators import ub_permission
from ai.models import CKDAssessment
from appointments.models import Appointment, Prescription
from lab.models import LabReport

from .forms import PatientForm
from .models import Patient


@ub_permission("view_patients")
def patient_list(request):
    q = request.GET.get("q", "").strip()
    patients = Patient.objects.order_by("-created_at")
    if q:
        patients = patients.filter(
            Q(name__icontains=q) | Q(patient_code__icontains=q) | Q(phone__icontains=q)
        )
    return render(request, "patient_list.html", {"patients": patients, "q": q})


@ub_permission("edit_patients")
def patient_create(request):
    form = PatientForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        patient = form.save()
        messages.success(request, f"{patient.name} registered successfully. Patient ID: {patient.patient_code}")
        return redirect("patient_list")
    return render(request, "patient_form.html", {"form": form})


@ub_permission("edit_patients")
def patient_update(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    form = PatientForm(request.POST or None, instance=patient)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{patient.name}'s information was updated.")
        return redirect("patient_list")
    return render(request, "patient_form.html", {"form": form, "patient": patient})


def _local(dt):
    """Aware datetime -> local naive datetime, so all events sort on one clock."""
    return timezone.localtime(dt).replace(tzinfo=None)


@ub_permission("view_patients")
def patient_detail(request, pk):
    p = get_object_or_404(Patient, pk=pk)
    can = request.user.can

    appointments = list(p.appointments.select_related("doctor", "doctor__department"))
    prescriptions = list(
        Prescription.objects.filter(appointment__patient=p)
        .select_related("appointment__doctor").prefetch_related("items").order_by("-created_at")
    )
    labs = list(p.lab_reports.select_related("test", "doctor"))
    admissions = list(p.admissions.select_related("bed__ward", "doctor"))
    dispenses = list(p.dispenses.prefetch_related("items__medicine"))
    bills = list(p.bills.all()) if can("billing") else []
    ckd_checks = list(CKDAssessment.objects.filter(patient=p))

    events = []
    for a in appointments:
        text = f"Token #{a.token_no} · {a.get_status_display()}" + (f" · {a.reason}" if a.reason else "")
        events.append({"when": datetime.combine(a.appointment_date, time.fromisoformat(a.time_slot)),
                       "type": "visit", "icon": "calendar2-check", "color": "primary",
                       "title": f"Appointment with {a.doctor.name}", "text": text, "url": None})
    for rx in prescriptions:
        meds = ", ".join(item.medicine_name for item in rx.items.all())
        events.append({"when": _local(rx.created_at), "type": "rx", "icon": "file-earmark-medical", "color": "success",
                       "title": f"Prescription by {rx.appointment.doctor.name}",
                       "text": f"Diagnosis: {rx.diagnosis}" + (f" · Medicines: {meds}" if meds else ""),
                       "url": reverse("prescription_detail", args=[rx.pk]) if can("view_prescriptions") else None})
    for r in labs:
        done = r.status == LabReport.Status.COMPLETED
        events.append({"when": _local(r.completed_at or r.ordered_at), "type": "lab", "icon": "clipboard2-pulse", "color": "info",
                       "title": f"Lab test: {r.test.name}",
                       "text": r.get_status_display() + (f" · {r.result[:120]}" if r.result else ""),
                       "url": reverse("lab_report_view", args=[r.pk]) if done and can("view_lab") else None})
    for adm in admissions:
        events.append({"when": _local(adm.admitted_at), "type": "ipd", "icon": "hospital", "color": "danger",
                       "title": f"Admitted to {adm.bed}", "text": adm.reason,
                       "url": reverse("admission_detail", args=[adm.pk]) if can("view_ipd") else None})
        if adm.discharged_at:
            events.append({"when": _local(adm.discharged_at), "type": "ipd", "icon": "box-arrow-right", "color": "secondary",
                           "title": f"Discharged after {adm.days} day(s)", "text": adm.discharge_summary[:150],
                           "url": reverse("discharge_summary", args=[adm.pk]) if can("view_ipd") else None})
    for d in dispenses:
        items = ", ".join(f"{i.medicine.name} x {i.quantity}" for i in d.items.all())
        events.append({"when": _local(d.dispensed_at), "type": "pharmacy", "icon": "bag-check", "color": "warning",
                       "title": "Medicines dispensed", "text": items, "url": None})
    for b in bills:
        events.append({"when": _local(b.created_at), "type": "bill", "icon": "receipt", "color": "dark",
                       "title": f"Bill {b.bill_no}", "text": f"Total Tk {b.total:,.2f} · {b.get_status_display()}",
                       "url": reverse("bill_detail", args=[b.pk])})
    for c in ckd_checks:
        events.append({"when": _local(c.created_at), "type": "ai", "icon": "cpu", "color": "primary",
                       "title": f"CKD risk check: {c.risk_level}", "text": f"Predicted risk {c.probability}%", "url": None})

    events.sort(key=lambda e: e["when"], reverse=True)

    context = {
        "p": p,
        "events": events,
        "current_admission": next((a for a in admissions if a.status == "ADMITTED"), None),
        "latest_rx": prescriptions[0] if prescriptions else None,
        "recent_labs": [r for r in labs if r.status == LabReport.Status.COMPLETED][:5],
        "stats": {
            "visits": sum(1 for a in appointments if a.status != Appointment.Status.CANCELLED),
            "prescriptions": len(prescriptions),
            "labs": len(labs),
            "admissions": len(admissions),
        },
        "total_billed": sum((b.total for b in bills), Decimal("0")),
        "total_due": sum((b.due for b in bills), Decimal("0")),
        "filters": [("all", "All"), ("visit", "Visits"), ("rx", "Prescriptions"), ("lab", "Lab"),
                    ("ipd", "Admissions"), ("pharmacy", "Pharmacy"), ("bill", "Billing"), ("ai", "AI checks")],
    }
    return render(request, "patient_detail.html", context)