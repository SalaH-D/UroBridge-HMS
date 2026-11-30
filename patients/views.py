from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import PatientForm
from .models import Patient


@login_required
def patient_list(request):
    q = request.GET.get("q", "").strip()
    patients = Patient.objects.order_by("-created_at")
    if q:
        patients = patients.filter(
            Q(name__icontains=q) | Q(patient_code__icontains=q) | Q(phone__icontains=q)
        )
    return render(request, "patient_list.html", {"patients": patients, "q": q})


@login_required
def patient_create(request):
    form = PatientForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        patient = form.save()
        messages.success(request, f"{patient.name} registered successfully. Patient ID: {patient.patient_code}")
        return redirect("patient_list")
    return render(request, "patient_form.html", {"form": form})


@login_required
def patient_update(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    form = PatientForm(request.POST or None, instance=patient)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{patient.name}'s information was updated.")
        return redirect("patient_list")
    return render(request, "patient_form.html", {"form": form, "patient": patient})