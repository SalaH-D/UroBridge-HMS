from django.contrib import messages
from django.db import transaction
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import ub_permission
from billing.models import Bill, BillItem

from .forms import AdmissionForm, DischargeForm
from .models import Admission, Bed, Ward


@ub_permission("view_ipd")
def bed_board(request):
    wards = Ward.objects.prefetch_related(
        Prefetch("beds", queryset=Bed.objects.order_by("bed_number"))
    )
    total = Bed.objects.count()
    occupied = Bed.objects.filter(status=Bed.Status.OCCUPIED).count()
    available = Bed.objects.filter(status=Bed.Status.AVAILABLE).count()
    context = {
        "wards": wards,
        "total": total,
        "occupied": occupied,
        "available": available,
        "occupancy": round(occupied * 100 / total) if total else 0,
    }
    return render(request, "bed_board.html", context)


@ub_permission("admit")
def admission_create(request):
    initial = {}
    for key in ("bed", "patient"):
        if request.GET.get(key):
            initial[key] = request.GET[key]
    form = AdmissionForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            adm = form.save(commit=False)
            adm.admitted_by = request.user
            adm.save()
            Bed.objects.filter(pk=adm.bed_id).update(status=Bed.Status.OCCUPIED)
        messages.success(request, f"{adm.patient.name} admitted to {adm.bed} ({adm.admission_no}).")
        return redirect("admission_detail", pk=adm.pk)
    return render(request, "admission_form.html", {"form": form})


@ub_permission("view_ipd")
def admission_list(request):
    status = request.GET.get("status", "ADMITTED")
    q = request.GET.get("q", "").strip()
    admissions = Admission.objects.select_related("patient", "bed__ward", "doctor")
    if status:
        admissions = admissions.filter(status=status)
    if q:
        admissions = admissions.filter(
            Q(admission_no__icontains=q) | Q(patient__name__icontains=q) | Q(patient__patient_code__icontains=q)
        )
    return render(request, "admission_list.html", {"admissions": admissions, "status": status, "q": q})


@ub_permission("view_ipd")
def admission_detail(request, pk):
    adm = get_object_or_404(Admission.objects.select_related("patient", "bed__ward", "doctor", "bill"), pk=pk)
    return render(request, "admission_detail.html", {"adm": adm, "form": DischargeForm(instance=adm)})


@ub_permission("discharge")
@require_POST
def admission_discharge(request, pk):
    adm = get_object_or_404(
        Admission.objects.select_related("patient", "bed__ward"), pk=pk, status=Admission.Status.ADMITTED
    )
    form = DischargeForm(request.POST, instance=adm)
    if not form.is_valid():
        return render(request, "admission_detail.html", {"adm": adm, "form": form})

    with transaction.atomic():
        adm = form.save(commit=False)
        adm.discharged_at = timezone.now()
        adm.status = Admission.Status.DISCHARGED
        adm.discharged_by = request.user

        bill = Bill.objects.create(patient=adm.patient)
        BillItem.objects.create(
            bill=bill,
            description=f"Bed charge: {adm.bed} - {adm.days} day(s) x Tk {adm.bed.ward.daily_charge:.0f}",
            amount=adm.bed_charge,
        )
        bill.refresh_status()
        adm.bill = bill
        adm.save()
        Bed.objects.filter(pk=adm.bed_id).update(status=Bed.Status.AVAILABLE)

    messages.success(
        request,
        f"{adm.patient.name} discharged after {adm.days} day(s). Bed charge Tk {adm.bed_charge:.2f} added to bill {bill.bill_no}.",
    )
    return redirect("admission_detail", pk=adm.pk)


@ub_permission("view_ipd")
def discharge_summary(request, pk):
    adm = get_object_or_404(
        Admission.objects.select_related("patient", "bed__ward", "doctor"), pk=pk, status=Admission.Status.DISCHARGED
    )
    return render(request, "discharge_summary.html", {"adm": adm})