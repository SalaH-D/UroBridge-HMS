from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import ub_permission

from .forms import MedicineForm
from .models import Medicine


@ub_permission("pharmacy")
def medicine_list(request):
    today = timezone.localdate()
    soon = today + timedelta(days=30)
    q = request.GET.get("q", "").strip()
    f = request.GET.get("filter", "")

    medicines = Medicine.objects.all()
    if q:
        medicines = medicines.filter(Q(name__icontains=q) | Q(manufacturer__icontains=q))
    if f == "low":
        medicines = medicines.filter(stock_quantity__lte=F("reorder_level"))
    elif f == "expiring":
        medicines = medicines.filter(expiry_date__range=(today, soon))
    elif f == "expired":
        medicines = medicines.filter(expiry_date__lt=today)

    all_meds = Medicine.objects.all()
    context = {
        "medicines": medicines,
        "q": q,
        "f": f,
        "total": all_meds.count(),
        "low_count": all_meds.filter(stock_quantity__lte=F("reorder_level")).count(),
        "expiring_count": all_meds.filter(expiry_date__range=(today, soon)).count(),
        "expired_count": all_meds.filter(expiry_date__lt=today).count(),
        "stock_value": sum((m.stock_value for m in all_meds), Decimal("0")),
    }
    return render(request, "medicine_list.html", context)


@ub_permission("pharmacy")
def medicine_create(request):
    form = MedicineForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        med = form.save()
        messages.success(request, f"{med.name} added to the inventory.")
        return redirect("medicine_list")
    return render(request, "medicine_form.html", {"form": form})


@ub_permission("pharmacy")
def medicine_update(request, pk):
    med = get_object_or_404(Medicine, pk=pk)
    form = MedicineForm(request.POST or None, instance=med)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{med.name} updated.")
        return redirect("medicine_list")
    return render(request, "medicine_form.html", {"form": form, "medicine": med})