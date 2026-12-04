"""
Medicine stock forecasting for UroBridge.

Method:
1. Build each medicine's daily usage for the last 60 days from dispensing records.
2. Forecast daily demand with simple exponential smoothing (alpha = 0.3),
   which gives more weight to recent days.
3. Days left = current stock / forecast daily demand.
4. Suggested order = demand x (30 days cover + 7 days supplier lead time
   + 3 days safety stock) - current stock.
5. Warn if part of the stock is likely to expire before it is used.
"""
import math
from collections import defaultdict
from datetime import timedelta

from django.db.models import Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import DispenseItem, Medicine

HISTORY_DAYS = 60
LEAD_TIME_DAYS = 7
SAFETY_DAYS = 3
COVER_DAYS = 30
ALPHA = 0.3

STATUS = {
    "OUT": {"label": "Out of stock", "color": "dark"},
    "CRITICAL": {"label": "Critical", "color": "danger"},
    "REORDER": {"label": "Reorder now", "color": "warning"},
    "OK": {"label": "Enough stock", "color": "success"},
    "NO_USAGE": {"label": "No recent use", "color": "secondary"},
}
STATUS_ORDER = {"OUT": 0, "CRITICAL": 1, "REORDER": 2, "OK": 3, "NO_USAGE": 4}


def _daily_usage(start):
    rows = (
        DispenseItem.objects.filter(dispense__dispensed_at__date__gte=start)
        .annotate(day=TruncDate("dispense__dispensed_at"))
        .values_list("medicine_id", "day")
        .annotate(qty=Sum("quantity"))
        .order_by()
    )
    usage = defaultdict(dict)
    for med_id, day, qty in rows:
        usage[med_id][day] = qty
    return usage


def exponential_smoothing(series, alpha=ALPHA):
    level = series[0]
    for value in series[1:]:
        level = alpha * value + (1 - alpha) * level
    return level


def forecast_all():
    today = timezone.localdate()
    start = today - timedelta(days=HISTORY_DAYS - 1)
    days = [start + timedelta(days=i) for i in range(HISTORY_DAYS)]
    usage = _daily_usage(start)
    critical_days = LEAD_TIME_DAYS + SAFETY_DAYS

    rows = []
    for med in Medicine.objects.all():
        series = [usage.get(med.id, {}).get(day, 0) for day in days]
        last30 = series[-30:]
        demand = exponential_smoothing(series)
        peak = max(last30) or 1

        row = {
            "med": med,
            "avg30": round(sum(last30) / 30, 2),
            "demand": round(demand, 2),
            "days_left": None,
            "stockout": None,
            "suggested": 0,
            "order_value": 0,
            "expiry_waste": 0,
            "spark": [round(v * 100 / peak) for v in last30],
        }

        if demand < 0.01:
            row["status"] = "OUT" if med.stock_quantity == 0 else "NO_USAGE"
        else:
            days_left = med.stock_quantity / demand
            row["days_left"] = math.floor(days_left)
            row["stockout"] = today + timedelta(days=math.floor(days_left))
            suggested = max(0, math.ceil(demand * (COVER_DAYS + LEAD_TIME_DAYS + SAFETY_DAYS) - med.stock_quantity))
            row["suggested"] = suggested
            row["order_value"] = med.unit_price * suggested

            days_to_expiry = (med.expiry_date - today).days
            if days_to_expiry < days_left:
                row["expiry_waste"] = max(0, math.floor(med.stock_quantity - demand * max(days_to_expiry, 0)))

            if med.stock_quantity == 0:
                row["status"] = "OUT"
            elif days_left <= critical_days:
                row["status"] = "CRITICAL"
            elif days_left <= critical_days * 2:
                row["status"] = "REORDER"
            else:
                row["status"] = "OK"

        row["status_info"] = STATUS[row["status"]]
        rows.append(row)

    rows.sort(key=lambda r: (STATUS_ORDER[r["status"]], r["days_left"] if r["days_left"] is not None else 10**9))
    return rows