"""Verify and idempotently import the pinned GRID3 Nigeria v4 dataset."""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.db.session import SessionLocal
from app.services.referral.facilities import import_grid3_v4_json

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / ".tools/datasets/GRID3_NGA_health_facilities_v4_0.geojson"
EXPECTED_SHA256 = "0eea1d7a5c44143cac9d82819c2f8d57e6646ab997e2f4784ec5fc9ac2c3eb44"
DATA_SOURCE = (
    "GRID3 NGA Health Facilities v4.0 (October 2026); GRID3/CIESIN; CC BY 4.0; "
    "https://data.grid3.org/datasets/GRID3::grid3-nga-health-facilities-v4-0; "
    f"SHA-256 {EXPECTED_SHA256}"
)


def main() -> None:
    if not DATASET.is_file():
        raise SystemExit("GRID3 v4 data is missing; run scripts/download_grid3_v4.py first")
    digest = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit("GRID3 v4 file checksum mismatch; no facilities were imported")
    with SessionLocal() as database:
        imported, errors = import_grid3_v4_json(
            database,
            DATASET,
            data_source=DATA_SOURCE,
            access_authorized=True,
        )
    print(f"Imported or refreshed {imported} source-labelled GRID3 v4 facility records.")
    print(f"Skipped {len(errors)} rows without usable coordinates or source identifiers.")
    print("Capability and live availability remain unknown unless separately verified.")


if __name__ == "__main__":
    main()
