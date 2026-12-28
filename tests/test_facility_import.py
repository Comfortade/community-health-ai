import pytest
from app.db.session import Base
from app.models import Facility
from app.services.referral.facilities import FacilityCsvMapping, import_facility_csv
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


def test_import_is_guarded_and_idempotent(tmp_path) -> None:
    file = tmp_path / "facilities.csv"
    file.write_text("code,title,kind,lat,lon,address\nF-1,Demo Clinic,clinic,6.5,3.4,Demo road\n")
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    mapping = FacilityCsvMapping(
        {"external_id": "code", "name": "title", "facility_type": "kind",
         "latitude": "lat", "longitude": "lon", "address": "address"},
        "user-provided permitted registry export",
    )
    with Session(engine) as database:
        with pytest.raises(PermissionError):
            import_facility_csv(database, file, mapping, access_authorized=False)
        assert import_facility_csv(database, file, mapping, access_authorized=True) == (1, [])
        assert import_facility_csv(database, file, mapping, access_authorized=True) == (1, [])
        assert len(list(database.scalars(select(Facility)))) == 1
    engine.dispose()
