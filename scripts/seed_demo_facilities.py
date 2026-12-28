"""Idempotently add clearly fictional facilities to the configured demo database."""

from app.db.session import SessionLocal
from app.models import Facility, FacilityAvailability
from sqlalchemy import select

DEMO_FACILITIES = (
    {
        "external_id": "synthetic-lagos-demo-001",
        "name": "Fictional Mainland Community Clinic",
        "facility_type": "fictional community clinic",
        "latitude": 6.5244,
        "longitude": 3.3792,
        "address": "Synthetic demonstration location, Lagos",
        "capabilities": {"first_aid": "confirmed", "x_ray": "unknown"},
        "emergency_services": "simulated; not a real service",
    },
    {
        "external_id": "synthetic-lagos-demo-002",
        "name": "Fictional Island Health Centre",
        "facility_type": "fictional health centre",
        "latitude": 6.4474,
        "longitude": 3.3903,
        "address": "Synthetic demonstration location, Lagos",
        "capabilities": {"first_aid": "confirmed", "x_ray": "confirmed"},
        "emergency_services": "simulated; not a real service",
    },
)


def main() -> None:
    with SessionLocal.begin() as database:
        for values in DEMO_FACILITIES:
            record = database.scalar(
                select(Facility).where(Facility.external_id == values["external_id"])
            )
            if record is None:
                record = Facility(**values, data_source="fictional synthetic demo seed",
                                  availability=FacilityAvailability.UNKNOWN, is_simulated=True)
                database.add(record)
    print(f"Ensured {len(DEMO_FACILITIES)} fictional synthetic facilities are present.")


if __name__ == "__main__":
    main()
