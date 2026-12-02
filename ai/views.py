from django.contrib import messages
from django.shortcuts import render

from accounts.decorators import ub_permission
from doctors.models import Doctor
from patients.models import Patient

from .forms import CKDForm
from .knowledge import HISTORY, SYMPTOM_GROUPS, SYMPTOMS, URGENCY, assess
from .models import CKDAssessment
from .predictor import load_metrics, load_model, predict_ckd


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


@ub_permission("ckd_risk")
def ckd_risk(request):
    initial = {}
    if request.GET.get("patient"):
        initial["patient"] = request.GET["patient"]
    form = CKDForm(request.POST or None, initial=initial)
    result = None

    if request.method == "POST" and form.is_valid():
        cd = form.cleaned_data
        values = {key: cd.get(key) for key in ["age", "bp", "bgr", "bu", "sc", "sod", "pot", "hemo"]}
        values["htn"] = 1 if cd.get("htn") else 0
        values["dm"] = 1 if cd.get("dm") else 0
        try:
            result = predict_ckd(values)
        except RuntimeError as error:
            messages.error(request, str(error))
        else:
            CKDAssessment.objects.create(
                patient=cd.get("patient"), inputs=values, probability=result["probability"],
                risk_level=result["level"], created_by=request.user,
            )

    context = {
        "form": form,
        "result": result,
        "history": CKDAssessment.objects.select_related("patient", "created_by")[:10],
        "metrics": load_metrics(),
        "model_ready": load_model() is not None,
    }
    return render(request, "ai_ckd_risk.html", context)