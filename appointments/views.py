from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import ub_permission
from doctors.models import Doctor

from .forms import AppointmentForm, PrescriptionForm, PrescriptionItemFormSet
from .models import Appointment, Prescription


def _own_only(request, queryset, field="doctor"):
    """Doctors see only their own appointments; everyone else sees all."""
    if request.user.is_doctor:
        return queryset.filter(**{field: request.user.doctor_profile})
    return queryset


@ub_permission("view_appointments")
def appointment_list(request):
    appointments = Appointment.objects.select_related(
        "patient", "doctor", "doctor__department", "prescription"
    )
    appointments = _own_only(request, appointments)

    f_date = request.GET.get("date", "")
    f_status = request.GET.get("status", "")
    f_doctor = request.GET.get("doctor", "")
    if f_date:
        appointments = appointments.filter(appointment_date=f_date)
    if f_status:
        appointments = appointments.filter(status=f_status)
    if f_doctor:
        appointments = appointments.filter(doctor_id=f_doctor)

    today = timezone.localdate()
    today_qs = _own_only(request, Appointment.objects.filter(appointment_date=today))
    context = {
        "appointments": appointments,
        "doctors": Doctor.objects.order_by("name"),
        "statuses": Appointment.Status.choices,
        "f_date": f_date,
        "f_status": f_status,
        "f_doctor": f_doctor,
        "today_count": today_qs.exclude(status=Appointment.Status.CANCELLED).count(),
    }
    return render(request, "appointment_list.html", context)


@ub_permission("book_appointments")
def appointment_create(request):
    initial = {"appointment_date": timezone.localdate()}
    if request.GET.get("patient"):
        initial["patient"] = request.GET["patient"]
    form = AppointmentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        appt = form.save()
        messages.success(
            request,
            f"Appointment booked. Token #{appt.token_no} with {appt.doctor.name} on "
            f"{appt.appointment_date:%d %b %Y} at {appt.get_time_slot_display()}.",
        )
        return redirect("appointment_list")
    return render(request, "appointment_form.html", {"form": form})


@ub_permission("manage_appointments")
@require_POST
def appointment_status(request, pk, status):
    appt = get_object_or_404(_own_only(request, Appointment.objects.all()), pk=pk)
    if status in Appointment.Status.values:
        appt.status = status
        appt.save(update_fields=["status"])
        messages.success(request, f"Token #{appt.token_no} ({appt.patient.name}) marked as {appt.get_status_display()}.")
    return redirect("appointment_list")


@ub_permission("prescribe")
def prescription_create(request, pk):
    appt = get_object_or_404(
        _own_only(request, Appointment.objects.select_related("patient", "doctor")), pk=pk
    )
    if hasattr(appt, "prescription"):
        return redirect("prescription_detail", pk=appt.prescription.pk)

    form = PrescriptionForm(request.POST or None)
    formset = PrescriptionItemFormSet(request.POST or None, instance=Prescription())
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        rx = form.save(commit=False)
        rx.appointment = appt
        rx.save()
        formset.instance = rx
        formset.save()
        appt.status = Appointment.Status.COMPLETED
        appt.save(update_fields=["status"])
        messages.success(request, f"Prescription saved for {appt.patient.name}.")
        return redirect("prescription_detail", pk=rx.pk)

    return render(request, "prescription_form.html", {"appt": appt, "form": form, "formset": formset})


@ub_permission("view_prescriptions")
def prescription_detail(request, pk):
    queryset = Prescription.objects.select_related(
        "appointment__patient", "appointment__doctor", "appointment__doctor__department"
    )
    queryset = _own_only(request, queryset, field="appointment__doctor")
    rx = get_object_or_404(queryset, pk=pk)
    return render(request, "prescription_print.html", {"rx": rx, "items": rx.items.all()})