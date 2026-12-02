from django.shortcuts import render

from accounts.decorators import ub_permission
from doctors.models import Doctor
from patients.models import Patient

from .knowledge import HISTORY, SYMPTOM_GROUPS, SYMPTOMS, URGENCY, assess


@ub_permission("ai_tools")
def symptom_checker(request):
    context = {
        "groups": [(name, [(key, SYMPTOMS[key]) for key in keys]) for name, keys in SYMPTOM_GROUPS],
        "history_options": HISTORY,
        "patients": Patient.objects.order_by("name"),
        "selected": set(),
        "history": set(),
        "age": "",
        "gender": "",
        "patient_id": "",
    }

    if request.method == "POST":
        selected = set(request.POST.getlist("symptoms")) & SYMPTOMS.keys()
        history = set(request.POST.getlist("history")) & HISTORY.keys()
        age_raw = request.POST.get("age", "").strip()
        gender = request.POST.get("gender", "")
        patient_id = request.POST.get("patient", "")

        # If a registered patient is chosen, fill age and gender from the record.
        if patient_id:
            patient = Patient.objects.filter(pk=patient_id).first()
            if patient:
                age_raw = age_raw or str(patient.age)
                gender = gender or patient.gender

        age = int(age_raw) if age_raw.isdigit() else None
        context.update(selected=selected, history=history, age=age_raw, gender=gender, patient_id=patient_id)

        if not selected:
            context["error"] = "Please tick at least one symptom."
        else:
            results, flags, overall = assess(selected, age, gender, history)
            for r in results:
                base_department = r["department"].split(" (")[0]
                r["doctors"] = Doctor.objects.filter(department__name__iexact=base_department)[:3]
            context.update(results=results, flags=flags, overall=URGENCY[overall], checked=True)

    return render(request, "ai_symptom_checker.html", context)