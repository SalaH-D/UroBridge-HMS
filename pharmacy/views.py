from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import ub_permission

from .forms import MedicineForm, StockInForm
from .models import Medicine, StockIn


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


@ub_permission("pharmacy")
def stock_in_create(request):
    initial = {}
    if request.GET.get("medicine"):
        initial["medicine"] = request.GET["medicine"]
    form = StockInForm(request.POST or None, initial=initial)

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            entry = form.save(commit=False)
            entry.received_by = request.user
            entry.save()

            med = Medicine.objects.select_for_update().get(pk=entry.medicine_id)
            # If the old stock is finished or expired, the new batch's expiry becomes the shelf expiry.
            if med.stock_quantity == 0 or med.is_expired:
                med.expiry_date = entry.expiry_date
            med.stock_quantity += entry.quantity
            med.save(update_fields=["stock_quantity", "expiry_date"])

        messages.success(
            request,
            f"Received {entry.quantity} units of {med.name} (Batch {entry.batch_no}). New stock: {med.stock_quantity}.",
        )
        return redirect("medicine_list")

    return render(request, "stock_in_form.html", {"form": form})


@ub_permission("pharmacy")
def stock_in_list(request):
    q = request.GET.get("q", "").strip()
    entries = StockIn.objects.select_related("medicine", "received_by")
    if q:
        entries = entries.filter(
            Q(medicine__name__icontains=q) | Q(batch_no__icontains=q) | Q(supplier__icontains=q)
        )

    today = timezone.localdate()
    this_month = StockIn.objects.filter(received_at__year=today.year, received_at__month=today.month)
    context = {
        "entries": entries,
        "q": q,
        "month_entries": this_month.count(),
        "month_units": sum(e.quantity for e in this_month),
        "month_cost": sum((e.total_cost for e in this_month), Decimal("0")),
    }
    return render(request, "stock_in_list.html", context)