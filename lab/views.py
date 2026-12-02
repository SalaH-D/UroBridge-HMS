from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import ub_permission
from appointments.models import Appointment
from billing.models import Bill, BillItem

from .forms import LabOrderForm, LabResultForm
from .models import LabReport


def _visible(request, queryset):
    """Doctors see only the tests they referred."""
    if request.user.is_doctor:
        return queryset.filter(doctor=request.user.doctor_profile)
    return queryset


@ub_permission("view_lab")
def lab_list(request):
    status = request.GET.get("status", "")
    q = request.GET.get("q", "").strip()
    base = _visible(request, LabReport.objects.select_related("patient", "test", "doctor"))
    reports = base
    if status:
        reports = reports.filter(status=status)
    if q:
        reports = reports.filter(
            Q(report_no__icontains=q) | Q(patient__name__icontains=q)
            | Q(patient__patient_code__icontains=q) | Q(test__name__icontains=q)
        )
    today = timezone.localdate()
    context = {
        "reports": reports,
        "status": status,
        "q": q,
        "ordered_count": base.filter(status=LabReport.Status.ORDERED).count(),
        "collected_count": base.filter(status=LabReport.Status.COLLECTED).count(),
        "completed_today": base.filter(status=LabReport.Status.COMPLETED, completed_at__date=today).count(),
    }
    return render(request, "lab_list.html", context)


@ub_permission("order_lab")
def lab_order_create(request):
    appt = None
    if request.GET.get("appointment"):
        appt = get_object_or_404(Appointment.objects.select_related("patient", "doctor"), pk=request.GET["appointment"])

    initial = {}
    if appt:
        initial = {"patient": appt.patient_id, "doctor": appt.doctor_id}
    elif request.GET.get("patient"):
        initial["patient"] = request.GET["patient"]
    if request.user.is_doctor and "doctor" not in initial:
        initial["doctor"] = request.user.doctor_profile.pk

    form = LabOrderForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        patient = form.cleaned_data["patient"]
        doctor = form.cleaned_data["doctor"]
        tests = form.cleaned_data["tests"]
        linked_appt = appt if appt and appt.patient_id == patient.pk else None

        with transaction.atomic():
            if linked_appt:
                bill, created = Bill.objects.get_or_create(appointment=linked_appt, defaults={"patient": patient})
                if created:
                    BillItem.objects.create(
                        bill=bill,
                        description=f"Consultation fee - {linked_appt.doctor.name}",
                        amount=linked_appt.doctor.consultation_fee,
                    )
            else:
                bill = Bill.objects.create(patient=patient)

            total = Decimal("0")
            for test in tests:
                LabReport.objects.create(
                    patient=patient, test=test, appointment=linked_appt, doctor=doctor,
                    bill=bill, ordered_by=request.user,
                )
                BillItem.objects.create(bill=bill, description=f"Lab test: {test.name}", amount=test.price)
                total += test.price
            bill.refresh_status()

        messages.success(
            request,
            f"{len(tests)} test(s) ordered for {patient.name}. Tk {total:.2f} added to bill {bill.bill_no}.",
        )
        return redirect("lab_list")

    return render(request, "lab_order_form.html", {"form": form, "appt": appt})


@ub_permission("lab")
@require_POST
def lab_collect(request, pk):
    report = get_object_or_404(LabReport, pk=pk, status=LabReport.Status.ORDERED)
    report.status = LabReport.Status.COLLECTED
    report.collected_at = timezone.now()
    report.save(update_fields=["status", "collected_at"])
    messages.success(request, f"Sample collected for {report.report_no} ({report.test.name}).")
    return redirect("lab_list")


@ub_permission("lab")
def lab_result(request, pk):
    report = get_object_or_404(LabReport.objects.select_related("patient", "test", "doctor"), pk=pk)
    form = LabResultForm(request.POST or None, request.FILES or None, instance=report)
    if request.method == "POST" and form.is_valid():
        r = form.save(commit=False)
        now = timezone.now()
        r.status = LabReport.Status.COMPLETED
        r.collected_at = r.collected_at or now
        r.completed_at = now
        r.reported_by = request.user
        r.save()
        messages.success(request, f"Result saved for {r.report_no} ({r.test.name}).")
        return redirect("lab_report_view", pk=r.pk)
    return render(request, "lab_result_form.html", {"form": form, "r": report})


@ub_permission("view_lab")
def lab_report_view(request, pk):
    report = get_object_or_404(
        _visible(request, LabReport.objects.select_related("patient", "test", "doctor", "reported_by")), pk=pk
    )
    if report.status != LabReport.Status.COMPLETED:
        messages.error(request, "This report is not ready yet.")
        return redirect("lab_list")
    return render(request, "lab_report_print.html", {"r": report})