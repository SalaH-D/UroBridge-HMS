from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import render

from doctors.models import Department, Doctor, Staff
from patients.models import Patient


@login_required
def dashboard(request):
    context = {
        "total_patients": Patient.objects.count(),
        "total_doctors": Doctor.objects.count(),
        "total_staff": Staff.objects.count(),
        "total_departments": Department.objects.count(),
        "recent_patients": Patient.objects.order_by("-created_at")[:5],
        "departments": Department.objects.annotate(doctor_count=Count("doctors")).order_by("name"),
    }
    return render(request, "dashboard.html", context)