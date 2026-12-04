ADMIN = "ADMIN"
DOCTOR = "DOCTOR"
NURSE = "NURSE"
RECEPTIONIST = "RECEPTIONIST"
PHARMACIST = "PHARMACIST"
LAB_TECH = "LAB_TECH"
ACCOUNTANT = "ACCOUNTANT"
PATIENT = "PATIENT"

PERMISSIONS = {
    "view_patients": {ADMIN, RECEPTIONIST, DOCTOR, NURSE},
    "edit_patients": {ADMIN, RECEPTIONIST},
    "view_appointments": {ADMIN, RECEPTIONIST, DOCTOR, NURSE},
    "book_appointments": {ADMIN, RECEPTIONIST},
    "manage_appointments": {ADMIN, RECEPTIONIST, DOCTOR},
    "prescribe": {ADMIN, DOCTOR},
    "view_prescriptions": {ADMIN, DOCTOR, NURSE, RECEPTIONIST, PHARMACIST},
    "billing": {ADMIN, ACCOUNTANT, RECEPTIONIST},
    "pharmacy": {ADMIN, PHARMACIST},
    "view_lab": {ADMIN, DOCTOR, LAB_TECH, RECEPTIONIST, NURSE},
    "order_lab": {ADMIN, DOCTOR, RECEPTIONIST},
    "lab": {ADMIN, LAB_TECH},
    "view_ipd": {ADMIN, RECEPTIONIST, NURSE, DOCTOR},
    "admit": {ADMIN, RECEPTIONIST, NURSE},
    "discharge": {ADMIN, DOCTOR, NURSE},
    "ai_tools": {ADMIN, DOCTOR, NURSE, RECEPTIONIST},
    "ckd_risk": {ADMIN, DOCTOR, NURSE},
    "manage_records": {ADMIN},
}