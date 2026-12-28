from app.db.session import Base
from app.models import Facility, FacilityAvailability
from app.services.referral.facilities import MockRouter, match_facilities
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


def make_database() -> tuple[object, Session]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session = Session(engine)
    session.add_all(
        [
            Facility(
                external_id="near",
                name="Fictional near facility",
                facility_type="clinic",
                latitude=6.52,
                longitude=3.38,
                address="demo",
                capabilities={"x_ray": "confirmed"},
                emergency_services="simulated",
                availability=FacilityAvailability.UNKNOWN,
                data_source="synthetic fixture",
                is_simulated=True,
            ),
            Facility(
                external_id="far",
                name="Fictional far facility",
                facility_type="clinic",
                latitude=7,
                longitude=4,
                address="demo",
                capabilities={},
                emergency_services="unknown",
                availability=FacilityAvailability.AVAILABLE,
                data_source="synthetic fixture",
                is_simulated=True,
            ),
            Facility(
                external_id="closed",
                name="Unavailable facility",
                facility_type="clinic",
                latitude=6.521,
                longitude=3.381,
                address="demo",
                capabilities={"x_ray": "confirmed"},
                emergency_services="unknown",
                availability=FacilityAvailability.UNAVAILABLE,
                data_source="synthetic fixture",
                is_simulated=True,
            ),
        ]
    )
    session.commit()
    return engine, session


def test_matching_keeps_unknown_distinct_and_filters_unavailable() -> None:
    engine, session = make_database()
    try:
        results = match_facilities(
            session,
            origin=(3.379, 6.524),
            required_capabilities={"x_ray"},
            consented=True,
            synthetic_location=True,
            requirements_authorized=True,
            router=MockRouter(),
        )
        assert [item.facility.external_id for item in results] == ["near"]
        assert "facility availability is unknown" in results[0].limitations
        assert "fictional facility and simulated capacity" in results[0].limitations
        assert results[0].route and results[0].route.simulated
    finally:
        session.close()
        engine.dispose()


def test_consent_and_non_synthetic_locations_are_required() -> None:
    engine, session = make_database()
    try:
        import pytest

        with pytest.raises(PermissionError):
            match_facilities(
                session,
                origin=(3.379, 6.524),
                required_capabilities=set(),
                consented=False,
                synthetic_location=True,
            )
        with pytest.raises(PermissionError):
            match_facilities(
                session,
                origin=(3.379, 6.524),
                required_capabilities=set(),
                consented=True,
                synthetic_location=False,
            )
        with pytest.raises(PermissionError):
            match_facilities(
                session,
                origin=(3.379, 6.524),
                required_capabilities=set(),
                consented=True,
                synthetic_location=True,
            )
    finally:
        session.close()
        engine.dispose()


def test_routing_failure_is_reported_as_a_match_limitation() -> None:
    engine, session = make_database()
    try:
        results = match_facilities(
            session,
            origin=(3.379, 6.524),
            required_capabilities=set(),
            consented=True,
            synthetic_location=True,
            requirements_authorized=True,
            router=MockRouter(fail=True),
        )
        assert results
        assert "route estimate unavailable" in results[0].limitations
        assert results[0].route is None
    finally:
        session.close()
        engine.dispose()


def test_grid3_v4_records_take_precedence_without_deleting_v3() -> None:
    engine, session = make_database()
    try:
        source_rows = []
        for version in ("v3", "v4"):
            source_rows.append(
                Facility(
                    external_id=f"grid3-{version}:same-source-id",
                    name=f"GRID3 {version.upper()} facility",
                    facility_type="clinic",
                    latitude=6.52,
                    longitude=3.38,
                    address="Synthetic State",
                    capabilities={},
                    emergency_services="unknown",
                    availability=FacilityAvailability.UNKNOWN,
                    data_source=f"GRID3 {version.upper()} synthetic fixture",
                    is_simulated=False,
                )
            )
        session.add_all(source_rows)
        session.commit()

        results = match_facilities(
            session,
            origin=(3.379, 6.524),
            required_capabilities=set(),
            consented=True,
            synthetic_location=True,
            requirements_authorized=True,
        )
        returned_ids = {item.facility.external_id for item in results}
        assert "grid3-v4:same-source-id" in returned_ids
        assert "grid3-v3:same-source-id" not in returned_ids
        assert session.query(Facility).filter_by(external_id="grid3-v3:same-source-id").one()
    finally:
        session.close()
        engine.dispose()
