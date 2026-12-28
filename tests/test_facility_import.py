import sqlite3

import pytest
from app.db.session import Base
from app.models import Facility, FacilityAvailability
from app.services.referral.facilities import (
    FacilityCsvMapping,
    import_facility_csv,
    import_grid3_geopackage,
    import_grid3_v4_json,
)
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


def test_import_is_guarded_and_idempotent(tmp_path) -> None:
    file = tmp_path / "facilities.csv"
    file.write_text("code,title,kind,lat,lon,address\nF-1,Demo Clinic,clinic,6.5,3.4,Demo road\n")
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    mapping = FacilityCsvMapping(
        {
            "external_id": "code",
            "name": "title",
            "facility_type": "kind",
            "latitude": "lat",
            "longitude": "lon",
            "address": "address",
        },
        "user-provided permitted registry export",
    )
    with Session(engine) as database:
        with pytest.raises(PermissionError):
            import_facility_csv(database, file, mapping, access_authorized=False)
        assert import_facility_csv(database, file, mapping, access_authorized=True) == (1, [])
        assert import_facility_csv(database, file, mapping, access_authorized=True) == (1, [])
        assert len(list(database.scalars(select(Facility)))) == 1
    engine.dispose()


def _synthetic_grid3_geopackage(path) -> None:
    with sqlite3.connect(path) as source:
        source.execute("CREATE TABLE gpkg_contents (table_name TEXT, data_type TEXT, srs_id INT)")
        source.execute(
            "CREATE TABLE gpkg_geometry_columns "
            "(table_name TEXT, column_name TEXT, geometry_type_name TEXT, srs_id INT)"
        )
        source.execute(
            "INSERT INTO gpkg_contents VALUES "
            "('GRID3_NGA_health_facilities_v3_0', 'features', 4326)"
        )
        source.execute(
            "INSERT INTO gpkg_geometry_columns VALUES "
            "('GRID3_NGA_health_facilities_v3_0', 'Shape', 'POINT', 4326)"
        )
        source.execute(
            "CREATE TABLE GRID3_NGA_health_facilities_v3_0 "
            "(unique_id TEXT, Shape BLOB, facility_name TEXT, facility_type TEXT, "
            "latitude REAL, longitude REAL, state_standard TEXT, lga_standard TEXT, "
            "settlement_name TEXT)"
        )
        source.executemany(
            "INSERT INTO GRID3_NGA_health_facilities_v3_0 VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    "synthetic-1",
                    "Synthetic Health Centre",
                    "clinic",
                    6.5,
                    3.4,
                    "Synthetic State",
                    "Synthetic LGA",
                    "Synthetic Town",
                ),
                (
                    "synthetic-2",
                    "Missing Coordinates Clinic",
                    "clinic",
                    None,
                    None,
                    "Synthetic State",
                    "Synthetic LGA",
                    "",
                ),
                (
                    "synthetic-1",
                    "Duplicate Source Row",
                    "clinic",
                    6.5,
                    3.4,
                    "Synthetic State",
                    "Synthetic LGA",
                    "Synthetic Town",
                ),
            ],
        )


def test_grid3_geopackage_import_checks_license_coordinates_and_is_idempotent(tmp_path) -> None:
    file = tmp_path / "synthetic-grid3.gpkg"
    _synthetic_grid3_geopackage(file)
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    source_label = "GRID3 NGA Health Facilities v3.0; CC BY 4.0; synthetic test"
    with Session(engine) as database:
        with pytest.raises(PermissionError):
            import_grid3_geopackage(
                database, file, data_source=source_label, access_authorized=False
            )
        imported, errors = import_grid3_geopackage(
            database, file, data_source=source_label, access_authorized=True
        )
        assert imported == 1
        assert errors == [
            "GRID3 row 2: duplicate source ID skipped",
            "GRID3 row 3: invalid facility fields",
        ]
        record = database.scalar(select(Facility))
        assert record is not None
        assert record.external_id == "grid3-v3:synthetic-1"
        assert record.address == "Synthetic State, Synthetic LGA, Synthetic Town"
        assert record.availability is FacilityAvailability.UNKNOWN
        assert record.capabilities == {}
        assert record.is_simulated is False
        assert record.data_source == source_label

        imported_again, repeated_errors = import_grid3_geopackage(
            database, file, data_source=source_label, access_authorized=True
        )
        assert imported_again == imported
        assert repeated_errors == errors
        assert len(list(database.scalars(select(Facility)))) == 1
    engine.dispose()


def test_grid3_v4_feature_collection_import_is_guarded_and_idempotent(tmp_path) -> None:
    file = tmp_path / "synthetic-grid3-v4.geojson"
    file.write_text(
        '{"type":"FeatureCollection","source_record_count":2,"features":['
        '{"type":"Feature","geometry":{"type":"Point","coordinates":[3.4,6.5]},'
        '"properties":{"unique_id":"v4-1","facility_name":"Synthetic Clinic",'
        '"facility_type":"Primary health centre","latitude":6.5,"longitude":3.4,'
        '"state_standard":"Synthetic State","lga_standard":"Synthetic LGA",'
        '"settlement_name":"Synthetic Town","functional":"Functional"}},'
        '{"type":"Feature","geometry":null,"properties":{"unique_id":"v4-2",'
        '"facility_name":"No Coordinates","latitude":null,"longitude":null}}]}'
    )
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    source_label = "GRID3 NGA Health Facilities v4.0; CC BY 4.0; synthetic test"
    with Session(engine) as database:
        with pytest.raises(PermissionError):
            import_grid3_v4_json(
                database, file, data_source=source_label, access_authorized=False
            )
        imported, errors = import_grid3_v4_json(
            database, file, data_source=source_label, access_authorized=True
        )
        assert imported == 1
        assert len(errors) == 1
        record = database.scalar(select(Facility))
        assert record is not None
        assert record.external_id == "grid3-v4:v4-1"
        assert record.address == "Synthetic State, Synthetic LGA, Synthetic Town"
        assert record.availability is FacilityAvailability.UNKNOWN
        assert record.capabilities == {}
        assert record.is_simulated is False
        assert import_grid3_v4_json(
            database, file, data_source=source_label, access_authorized=True
        )[0] == 1
        assert len(list(database.scalars(select(Facility)))) == 1
    engine.dispose()
