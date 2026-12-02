"""
Knowledge base for the UroBridge Smart Symptom Checker.

A rule-based expert system: each condition has weighted symptoms. The checker
adds up the weights of the symptoms the patient has, turns the score into a
match percentage, and looks for red-flag combinations that need urgent care.
It supports triage only; it does not diagnose.
"""

SYMPTOMS = {
    "flank_pain": "Pain in the side or back (flank)",
    "colicky_pain": "Sharp pain in waves, spreading to the groin",
    "lower_abd_pain": "Lower abdominal pain or swelling",
    "graft_pain": "Pain over the transplanted kidney",
    "blood_urine": "Blood in urine",
    "painless_blood": "Blood in urine without any pain",
    "clots": "Blood clots in urine",
    "cloudy": "Cloudy or foul-smelling urine",
    "low_urine": "Passing much less urine than usual",
    "burning": "Burning or pain while passing urine",
    "frequency": "Passing urine very often",
    "urgency": "Sudden strong urge to pass urine",
    "urge_leak": "Leaking urine before reaching the toilet",
    "nocturia": "Waking at night to pass urine",
    "weak_stream": "Weak or slow urine stream",
    "hesitancy": "Difficulty starting urination",
    "incomplete": "Bladder does not feel fully empty",
    "retention": "Unable to pass urine at all",
    "fever": "Fever",
    "chills": "Shivering or chills",
    "nausea": "Nausea or vomiting",
    "swelling": "Swelling of legs, feet or face",
    "tiredness": "Unusual tiredness or weakness",
    "weight_loss": "Unexplained weight loss",
    "erectile": "Difficulty getting or keeping an erection",
}

SYMPTOM_GROUPS = [
    ("Pain", ["flank_pain", "colicky_pain", "lower_abd_pain", "graft_pain"]),
    ("Changes in urine", ["blood_urine", "painless_blood", "clots", "cloudy", "low_urine"]),
    ("Passing urine", ["burning", "frequency", "urgency", "urge_leak", "nocturia",
                       "weak_stream", "hesitancy", "incomplete", "retention"]),
    ("General", ["fever", "chills", "nausea", "swelling", "tiredness", "weight_loss"]),
    ("Sexual health", ["erectile"]),
]

HISTORY = {
    "diabetes": "Diabetes",
    "hypertension": "High blood pressure",
    "transplant": "Kidney transplant recipient",
}

URGENCY = {
    "emergency": {"rank": 4, "color": "danger", "icon": "exclamation-octagon-fill",
                  "label": "Emergency - go to the emergency department now"},
    "urgent": {"rank": 3, "color": "warning", "icon": "alarm-fill",
               "label": "See a doctor today"},
    "soon": {"rank": 2, "color": "info", "icon": "calendar-check-fill",
             "label": "Book an appointment within a few days"},
    "routine": {"rank": 1, "color": "success", "icon": "check-circle-fill",
                "label": "A routine check-up is enough"},
}

CONDITIONS = [
    {"name": "Kidney or ureteric stone", "department": "Urology", "urgency": "soon",
     "weights": {"flank_pain": 3, "colicky_pain": 3, "blood_urine": 2, "nausea": 1, "burning": 1},
     "advice": "Drink plenty of water. An ultrasound (USG KUB) or X-ray KUB is usually needed."},
    {"name": "Urinary tract infection (UTI)", "department": "Urology", "urgency": "soon",
     "weights": {"burning": 3, "frequency": 2, "urgency": 2, "cloudy": 2, "lower_abd_pain": 1, "fever": 1},
     "advice": "Urine R/E and urine culture tests help confirm the infection."},
    {"name": "Kidney infection (pyelonephritis)", "department": "Urology", "urgency": "urgent",
     "weights": {"chills": 3, "fever": 2, "flank_pain": 2, "burning": 1, "nausea": 1},
     "advice": "Needs prompt antibiotic treatment. The patient should see a doctor today."},
    {"name": "Enlarged prostate (BPH)", "department": "Urology", "urgency": "routine",
     "weights": {"weak_stream": 3, "hesitancy": 2, "nocturia": 2, "incomplete": 2, "frequency": 1},
     "male_only": True, "age_min": 45,
     "advice": "Uroflowmetry, ultrasound and a PSA test are commonly advised."},
    {"name": "Overactive bladder", "department": "Urology", "urgency": "routine",
     "weights": {"urgency": 3, "urge_leak": 3, "frequency": 2, "nocturia": 1},
     "advice": "Bladder training and medicines often help."},
    {"name": "Acute urinary retention", "department": "Emergency", "urgency": "emergency",
     "weights": {"retention": 5, "lower_abd_pain": 2},
     "advice": "The bladder needs to be drained with a catheter urgently."},
    {"name": "Possible urological cancer (needs evaluation)", "department": "Uro-Oncology", "urgency": "soon",
     "weights": {"painless_blood": 4, "clots": 2, "weight_loss": 2, "tiredness": 1},
     "age_min": 40,
     "advice": "Painless blood in urine must always be checked. Urine cytology, ultrasound and cystoscopy may be advised."},
    {"name": "Chronic kidney disease (CKD)", "department": "Urology (Nephrology review)", "urgency": "soon",
     "weights": {"swelling": 3, "low_urine": 2, "tiredness": 2, "nausea": 1},
     "history_bonus": {"diabetes": 2, "hypertension": 2},
     "advice": "Serum creatinine, blood urea and urine R/E help assess kidney function."},
    {"name": "Erectile dysfunction", "department": "Urology (Andrology)", "urgency": "routine",
     "weights": {"erectile": 5}, "male_only": True,
     "advice": "Common and treatable. Blood sugar and hormone tests may be advised."},
    {"name": "Transplant kidney problem", "department": "Transplant team", "urgency": "urgent",
     "weights": {"graft_pain": 3, "low_urine": 3, "fever": 2, "swelling": 1}, "requires": "transplant",
     "advice": "Contact the transplant team today. Creatinine and tacrolimus level tests are usually needed."},
]


def _red_flags(symptoms, history):
    flags = []
    if "retention" in symptoms:
        flags.append({"level": "emergency", "text": "Being unable to pass urine is an emergency."})
    if {"fever", "chills", "flank_pain"} <= symptoms:
        flags.append({"level": "urgent", "text": "Fever with chills and flank pain can mean a serious kidney infection."})
    if "clots" in symptoms:
        flags.append({"level": "urgent", "text": "Blood clots in urine need same-day care."})
    if "transplant" in history and ({"fever", "low_urine"} & symptoms):
        flags.append({"level": "urgent", "text": "A transplant patient with fever or low urine needs the transplant team today."})
    return flags


def assess(symptoms, age=None, gender="", history=None):
    """Return (top 3 conditions, red flags, overall urgency key)."""
    history = history or set()
    results = []
    for cond in CONDITIONS:
        if cond.get("male_only") and gender != "M":
            continue
        if cond.get("requires") and cond["requires"] not in history:
            continue

        weights = cond["weights"]
        score = sum(w for key, w in weights.items() if key in symptoms)
        if score == 0:
            continue
        max_score = sum(weights.values())

        bonus = cond.get("history_bonus", {})
        max_score += sum(bonus.values())
        score += sum(w for key, w in bonus.items() if key in history)

        if cond.get("age_min"):
            max_score += 1
            if age and age >= cond["age_min"]:
                score += 1

        results.append({
            **cond,
            "match": round(score * 100 / max_score),
            "matched": [SYMPTOMS[key] for key in weights if key in symptoms],
            "urgency_info": URGENCY[cond["urgency"]],
        })
    results = [r for r in results if r["match"] >= 20]
    results.sort(key=lambda r: r["match"], reverse=True)
    top = results[:3]
    flags = _red_flags(symptoms, history)

    levels = [f["level"] for f in flags] + [r["urgency"] for r in top if r["match"] >= 40]
    overall = max(levels, key=lambda lv: URGENCY[lv]["rank"]) if levels else "routine"
    return top, flags, overall