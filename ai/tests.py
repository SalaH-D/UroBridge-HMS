from unittest import skipUnless

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import User
from ai.forms import CKDForm
from ai.knowledge import assess
from ai.models import CKDAssessment
from ai.predictor import load_model, predict_ckd
from config.factories import PASSWORD, make_patient, make_user

MODEL_READY = load_model() is not None
NO_MODEL = "CKD model file not found. Run: python ai/ml/train_ckd_model.py"

HEALTHY = {"age": 30, "bp": 70, "bgr": 100, "bu": 25, "sc": 0.9, "sod": 140, "pot": 4.2, "hemo": 14.5, "htn": 0, "dm": 0}
AT_RISK = {"age": 60, "bp": 90, "bgr": 250, "bu": 80, "sc": 3.5, "sod": 132, "pot": 5.2, "hemo": 9.5, "htn": 1, "dm": 1}


class SymptomCheckerTests(SimpleTestCase):
    """Smart feature 1: rule-based expert system."""

    def test_kidney_stone_is_top_match(self):
        top, flags, overall = assess({"flank_pain", "colicky_pain", "blood_urine", "nausea"}, 35, "M")
        self.assertEqual(top[0]["name"], "Kidney or ureteric stone")
        self.assertEqual(top[0]["match"], 90)
        self.assertEqual(flags, [])

    def test_urine_retention_is_an_emergency(self):
        top, flags, overall = assess({"retention", "lower_abd_pain"}, 60, "M")
        self.assertEqual(top[0]["name"], "Acute urinary retention")
        self.assertEqual(overall, "emergency")
        self.assertTrue(flags)

    def test_bph_is_suggested_only_for_men(self):
        symptoms = {"weak_stream", "hesitancy", "nocturia", "incomplete"}
        men = [r["name"] for r in assess(symptoms, 65, "M")[0]]
        women = [r["name"] for r in assess(symptoms, 65, "F")[0]]
        self.assertIn("Enlarged prostate (BPH)", men)
        self.assertNotIn("Enlarged prostate (BPH)", women)

    def test_transplant_problem_needs_transplant_history(self):
        symptoms = {"graft_pain", "low_urine", "fever"}
        without = [r["name"] for r in assess(symptoms, 40, "M")[0]]
        with_transplant = assess(symptoms, 40, "M", {"transplant"})[0]
        self.assertNotIn("Transplant kidney problem", without)
        self.assertEqual(with_transplant[0]["name"], "Transplant kidney problem")


@skipUnless(MODEL_READY, NO_MODEL)
class CKDPredictorTests(SimpleTestCase):
    """Smart feature 2: machine learning CKD risk model."""

    def test_healthy_values_give_low_risk(self):
        result = predict_ckd(HEALTHY)
        self.assertEqual(result["level"], "Low")
        self.assertEqual(result["findings"], [])

    def test_abnormal_values_give_high_risk(self):
        result = predict_ckd(AT_RISK)
        self.assertEqual(result["level"], "High")
        self.assertIn("Serum creatinine is high (3.5 mg/dL)", result["findings"])
        self.assertIn("Haemoglobin is low (9.5 g/dL)", result["findings"])

    def test_probability_is_between_0_and_100(self):
        for values in (HEALTHY, AT_RISK):
            probability = predict_ckd(values)["probability"]
            self.assertGreaterEqual(probability, 0)
            self.assertLessEqual(probability, 100)

    def test_missing_optional_values_are_handled(self):
        values = dict(AT_RISK, bgr=None, sod=None, pot=None)
        self.assertEqual(predict_ckd(values)["level"], "High")


class CKDPageTests(TestCase):
    def form_data(self, **changes):
        data = {k: v for k, v in HEALTHY.items() if k not in ("htn", "dm")}
        data.update(changes)
        return data

    def test_age_is_required_without_a_patient(self):
        data = self.form_data()
        del data["age"]
        form = CKDForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("age", form.errors)

    def test_age_is_taken_from_the_patient_record(self):
        patient = make_patient(age=50)
        data = self.form_data(patient=patient.pk)
        del data["age"]
        form = CKDForm(data=data)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["age"], 50)

    @skipUnless(MODEL_READY, NO_MODEL)
    def test_prediction_is_saved(self):
        make_user("doc", User.Role.DOCTOR)
        self.client.login(username="doc", password=PASSWORD)
        response = self.client.post(reverse("ckd_risk"), self.form_data())
        self.assertEqual(response.status_code, 200)
        assessment = CKDAssessment.objects.get()
        self.assertEqual(assessment.risk_level, "Low")