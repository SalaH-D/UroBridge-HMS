import math
import re
from datetime import timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import zip_longest

from django.contrib import messages
from django.db import transaction
from django.db.models import F, Q
from django.forms import formset_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import ub_permission
from appointments.models import Prescription
from billing.models import Bill, BillItem

from .forecast import COVER_DAYS, HISTORY_DAYS, LEAD_TIME_DAYS, forecast_all
from .forms import DispenseLineForm, MedicineForm, StockInForm
from .models import Dispense, DispenseItem, Medicine, StockIn


# ---------------------------------------------------------------- inventory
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


# ---------------------------------------------------------------- stock in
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


# ---------------------------------------------------------------- dispense helpers
def match_medicine(text):
    """Find the stock medicine that matches what the doctor wrote, e.g. 'Cap. Tamsulosin 0.4 mg'."""
    cleaned = re.sub(r"^(tab|tablet|cap|capsule|syp|syr|syrup|inj|injection|susp)\.?\s+", "",
                     text.strip(), flags=re.IGNORECASE)
    words = cleaned.split()
    for n in (3, 2, 1):
        if len(words) >= n:
            med = Medicine.objects.filter(name__icontains=" ".join(words[:n])).first()
            if med:
                return med
    return None


def suggest_quantity(dosage, duration):
    """'1+0+1' for '30 days' -> 60. Returns None when it cannot be worked out."""
    try:
        per_day = sum(Fraction(part.strip()) for part in dosage.split("+") if part.strip())
    except (ValueError, ZeroDivisionError):
        return None
    numbers = re.findall(r"\d+", duration)
    if not numbers or per_day <= 0:
        return None
    days = int(numbers[0])
    text = duration.lower()
    if "month" in text:
        days *= 30
    elif "week" in text:
        days *= 7
    return math.ceil(per_day * days)


# ---------------------------------------------------------------- dispense pages
@ub_permission("pharmacy")
def dispense_list(request):
    pending = (
        Prescription.objects.filter(dispenses__isnull=True)
        .select_related("appointment__patient", "appointment__doctor")
        .prefetch_related("items")
        .order_by("-created_at")
    )
    recent = (
        Dispense.objects.select_related("patient", "dispensed_by", "bill")
        .prefetch_related("items__medicine")[:30]
    )
    today = timezone.localdate()
    today_qs = Dispense.objects.filter(dispensed_at__date=today).prefetch_related("items")
    context = {
        "pending": pending,
        "recent": recent,
        "today_count": today_qs.count(),
        "today_value": sum((d.total for d in today_qs), Decimal("0")),
    }
    return render(request, "dispense_list.html", context)


@ub_permission("pharmacy")
def dispense_create(request, pk):
    rx = get_object_or_404(
        Prescription.objects.select_related("appointment__patient", "appointment__doctor"), pk=pk
    )
    appt = rx.appointment
    items = list(rx.items.all())

    initial = []
    for item in items:
        med = match_medicine(item.medicine_name)
        usable = med and med.stock_quantity > 0 and not med.is_expired
        initial.append({
            "medicine": med.pk if usable else None,
            "quantity": suggest_quantity(item.dosage, item.duration),
        })

    DispenseFormSet = formset_factory(DispenseLineForm, extra=2)
    formset = DispenseFormSet(request.POST or None, initial=initial)

    if request.method == "POST" and formset.is_valid():
        # Combine lines: the same medicine on two lines becomes one.
        lines = {}
        for form in formset:
            med = form.cleaned_data.get("medicine")
            qty = form.cleaned_data.get("quantity")
            if med and qty:
                lines[med.pk] = lines.get(med.pk, 0) + qty

        if not lines:
            messages.error(request, "Select at least one medicine to dispense.")
        else:
            try:
                with transaction.atomic():
                    bill, created = Bill.objects.get_or_create(appointment=appt, defaults={"patient": appt.patient})
                    if created:
                        BillItem.objects.create(
                            bill=bill,
                            description=f"Consultation fee - {appt.doctor.name}",
                            amount=appt.doctor.consultation_fee,
                        )
                    dispense = Dispense.objects.create(
                        prescription=rx, patient=appt.patient, bill=bill, dispensed_by=request.user
                    )
                    total = Decimal("0")
                    for med_pk, qty in lines.items():
                        med = Medicine.objects.select_for_update().get(pk=med_pk)
                        if qty > med.stock_quantity:
                            raise ValueError(f"Only {med.stock_quantity} of {med.name} left in stock.")
                        med.stock_quantity -= qty
                        med.save(update_fields=["stock_quantity"])
                        DispenseItem.objects.create(dispense=dispense, medicine=med, quantity=qty, unit_price=med.unit_price)
                        line_total = med.unit_price * qty
                        BillItem.objects.create(bill=bill, description=f"Medicine: {med.name} x {qty}", amount=line_total)
                        total += line_total
                    bill.refresh_status()
            except ValueError as error:
                messages.error(request, str(error))
            else:
                messages.success(
                    request,
                    f"Dispensed {len(lines)} medicine(s) to {appt.patient.name}. "
                    f"Tk {total:.2f} added to bill {bill.bill_no}.",
                )
                return redirect("dispense_list")

    rows = list(zip_longest(items, formset))
    return render(request, "dispense_form.html", {"rx": rx, "appt": appt, "formset": formset, "rows": rows})
# ---------------------------------------------------------------- forecast
@ub_permission("pharmacy")
def stock_forecast(request):
    rows = forecast_all()
    context = {
        "rows": rows,
        "critical": sum(1 for r in rows if r["status"] in ("OUT", "CRITICAL")),
        "reorder": sum(1 for r in rows if r["status"] == "REORDER"),
        "expiry_risk": sum(1 for r in rows if r["expiry_waste"]),
        "order_value": sum((r["order_value"] for r in rows), Decimal("0")),
        "history_days": HISTORY_DAYS,
        "lead_days": LEAD_TIME_DAYS,
        "cover_days": COVER_DAYS,
    }
    return render(request, "stock_forecast.html", context)