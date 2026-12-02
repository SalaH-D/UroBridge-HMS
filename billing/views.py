from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from appointments.models import Appointment

from .forms import BillItemForm, DiscountForm, PaymentForm
from .models import Bill, BillItem, Payment
from accounts.decorators import ub_permission


@ub_permission("billing")
def bill_list(request):
    q = request.GET.get("q", "").strip()
    f_status = request.GET.get("status", "")
    bills = Bill.objects.select_related("patient")
    if q:
        bills = bills.filter(
            Q(bill_no__icontains=q) | Q(patient__name__icontains=q) | Q(patient__patient_code__icontains=q)
        )
    if f_status:
        bills = bills.filter(status=f_status)

    today = timezone.localdate()
    today_collection = Payment.objects.filter(paid_at__date=today).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    total_due = sum((b.due for b in Bill.objects.exclude(status=Bill.Status.PAID)), Decimal("0"))

    context = {
        "bills": bills,
        "q": q,
        "f_status": f_status,
        "statuses": Bill.Status.choices,
        "today_collection": today_collection,
        "total_due": total_due,
        "bill_count": Bill.objects.count(),
    }
    return render(request, "bill_list.html", context)


@ub_permission("billing")
@require_POST
def bill_from_appointment(request, pk):
    appt = get_object_or_404(Appointment.objects.select_related("patient", "doctor"), pk=pk)
    bill, created = Bill.objects.get_or_create(appointment=appt, defaults={"patient": appt.patient})
    if created:
        BillItem.objects.create(
            bill=bill,
            description=f"Consultation fee - {appt.doctor.name}",
            amount=appt.doctor.consultation_fee,
        )
        bill.refresh_status()
        messages.success(request, f"Bill {bill.bill_no} created for {appt.patient.name}.")
    return redirect("bill_detail", pk=bill.pk)


@ub_permission("billing")
def bill_detail(request, pk):
    bill = get_object_or_404(Bill.objects.select_related("patient", "appointment__doctor"), pk=pk)

    item_form = BillItemForm(prefix="item")
    discount_form = DiscountForm(prefix="disc", bill=bill, initial={"discount": bill.discount})
    payment_form = PaymentForm(prefix="pay", bill=bill, initial={"amount": bill.due})

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "add_item":
            item_form = BillItemForm(request.POST, prefix="item")
            if item_form.is_valid():
                item = item_form.save(commit=False)
                item.bill = bill
                item.save()
                bill.refresh_status()
                messages.success(request, f"Added: {item.description}")
                return redirect("bill_detail", pk=bill.pk)

        elif action == "discount":
            discount_form = DiscountForm(request.POST, prefix="disc", bill=bill)
            if discount_form.is_valid():
                bill.discount = discount_form.cleaned_data["discount"]
                bill.save(update_fields=["discount"])
                bill.refresh_status()
                messages.success(request, "Discount updated.")
                return redirect("bill_detail", pk=bill.pk)

        elif action == "pay":
            payment_form = PaymentForm(request.POST, prefix="pay", bill=bill)
            if payment_form.is_valid():
                payment = payment_form.save(commit=False)
                payment.bill = bill
                payment.received_by = request.user
                payment.save()
                bill.refresh_status()
                messages.success(request, f"Payment of Tk {payment.amount} received ({payment.get_method_display()}).")
                return redirect("bill_detail", pk=bill.pk)

    context = {
        "bill": bill,
        "items": bill.items.all(),
        "payments": bill.payments.select_related("received_by"),
        "item_form": item_form,
        "discount_form": discount_form,
        "payment_form": payment_form,
    }
    return render(request, "bill_detail.html", context)


@ub_permission("billing")
def bill_receipt(request, pk):
    bill = get_object_or_404(Bill.objects.select_related("patient", "appointment__doctor"), pk=pk)
    return render(request, "bill_receipt.html", {
        "bill": bill,
        "items": bill.items.all(),
        "payments": bill.payments.all(),
    })