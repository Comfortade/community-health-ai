"""Import the verified GRID3 v3.0 data into the local demo directory."""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.db.session import SessionLocal
from app.services.referral.facilities import import_grid3_geopackage

DATASET = Path(".tools/datasets/GRID3_NGA_health_facilities_v3_0.gpkg")
EXPECTED_SHA256 = "db66a5536009c8fc39b30b25b80fd7b99e9f54d8baba40f9f29a005e839f81bd"
DATA_SOURCE = (
    "GRID3 NGA Health Facilities v3.0; GRID3; CC BY 4.0; "
    "https://data.humdata.org/dataset/a1e3e4bc-3699-4fe1-bd17-b38f4e7108d2; "
    f"SHA-256 {EXPECTED_SHA256}"
)


def main() -> None:
    if not DATASET.is_file():
        raise SystemExit("GRID3 data is missing; run scripts/download_grid3_ranges.py first")
    digest = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit("GRID3 file checksum mismatch; no facilities were imported")

    with SessionLocal() as database:
        imported, errors = import_grid3_geopackage(
            database,
            DATASET,
            data_source=DATA_SOURCE,
            access_authorized=True,
        )
    print(f"Imported or refreshed {imported} source-labelled GRID3 facilities.")
    print(f"Skipped {len(errors)} rows with missing or invalid source fields.")
    print("Capability and live availability remain unknown unless separately verified.")


if __name__ == "__main__":
    main()
