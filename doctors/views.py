from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import ub_permission

from .forms import DepartmentForm, DoctorForm, StaffForm
from .models import Department, Doctor, Staff


def _save_form(request, form_class, instance, title, back, icon):
    """Shared add / edit page for doctors, departments and staff."""
    form = form_class(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f"{obj} saved.")
        return redirect(back)
    return render(request, "record_form.html", {
        "form": form, "title": title, "back": back, "icon": icon, "editing": instance is not None,
    })


# ---------------------------------------------------------------- doctors
@login_required
def doctor_list(request):
    today = timezone.localdate()
    q = request.GET.get("q", "").strip()
    dept = request.GET.get("department", "")

    doctors = (
        Doctor.objects.select_related("department")
        .annotate(
            today_count=Count("appointments", filter=Q(appointments__appointment_date=today)
                              & ~Q(appointments__status="CANCELLED")),
            patient_count=Count("appointments__patient", distinct=True),
        )
        .order_by("department__name", "name")
    )
    if q:
        doctors = doctors.filter(Q(name__icontains=q) | Q(specialization__icontains=q) | Q(phone__icontains=q))
    if dept:
        doctors = doctors.filter(department_id=dept)

    return render(request, "doctor_list.html", {
        "doctors": doctors,
        "departments": Department.objects.order_by("name"),
        "q": q,
        "dept": dept,
        "total": Doctor.objects.count(),
    })


@ub_permission("manage_records")
def doctor_create(request):
    return _save_form(request, DoctorForm, None, "Add Doctor", "doctor_list", "person-badge")


@ub_permission("manage_records")
def doctor_update(request, pk):
    doctor = get_object_or_404(Doctor, pk=pk)
    return _save_form(request, DoctorForm, doctor, f"Edit {doctor.name}", "doctor_list", "person-badge")


# ---------------------------------------------------------------- departments
@login_required
def department_list(request):
    staff_counts = dict(Staff.objects.values_list("department").annotate(n=Count("id")))
    departments = list(
        Department.objects.annotate(doctor_count=Count("doctors")).prefetch_related("doctors").order_by("name")
    )
    for d in departments:
        d.staff_count = staff_counts.get(d.pk, 0)
    return render(request, "department_list.html", {"departments": departments})


@ub_permission("manage_records")
def department_create(request):
    return _save_form(request, DepartmentForm, None, "Add Department", "department_list", "hospital")


@ub_permission("manage_records")
def department_update(request, pk):
    department = get_object_or_404(Department, pk=pk)
    return _save_form(request, DepartmentForm, department, f"Edit {department.name}", "department_list", "hospital")


# ---------------------------------------------------------------- staff
@ub_permission("manage_records")
def staff_list(request):
    q = request.GET.get("q", "").strip()
    role = request.GET.get("role", "")
    staff = Staff.objects.select_related("department", "user").order_by("name")
    if q:
        staff = staff.filter(Q(name__icontains=q) | Q(phone__icontains=q))
    if role:
        staff = staff.filter(role=role)
    return render(request, "staff_list.html", {
        "staff": staff,
        "roles": Staff._meta.get_field("role").choices,
        "q": q,
        "role": role,
        "total": Staff.objects.count(),
    })


@ub_permission("manage_records")
def staff_create(request):
    return _save_form(request, StaffForm, None, "Add Staff Member", "staff_list", "person-workspace")


@ub_permission("manage_records")
def staff_update(request, pk):
    member = get_object_or_404(Staff, pk=pk)
    return _save_form(request, StaffForm, member, f"Edit {member.name}", "staff_list", "person-workspace")