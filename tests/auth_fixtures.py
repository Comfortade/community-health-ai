"""Ephemeral credentials used only by the local automated test process."""

from secrets import token_urlsafe

PATIENT_TOKEN = token_urlsafe(32)
CLINICIAN_TOKEN = token_urlsafe(32)
FACILITY_TOKEN = token_urlsafe(32)
FACILITY_ID = "synthetic-lagos-demo-001"
PROFESSIONAL_ACCOUNTS = f"{CLINICIAN_TOKEN}:reviewer,{FACILITY_TOKEN}:{FACILITY_ID}"
PATIENT_HEADERS = {"Authorization": f"Bearer {PATIENT_TOKEN}"}
CLINICIAN_HEADERS = {"Authorization": f"Bearer {CLINICIAN_TOKEN}"}
FACILITY_HEADERS = {"Authorization": f"Bearer {FACILITY_TOKEN}"}
