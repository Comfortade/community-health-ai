"""PostgreSQL-specific schema and optional connection integration checks."""

import os

import pytest
from app.models import Patient, PatientCase
from sqlalchemy import create_engine, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable


@pytest.mark.postgresql
def test_postgresql_schema_ddl_uses_uuid_json_and_foreign_keys() -> None:
    patient_ddl = str(CreateTable(Patient.__table__).compile(dialect=postgresql.dialect()))
    case_ddl = str(CreateTable(PatientCase.__table__).compile(dialect=postgresql.dialect()))

    assert "UUID" in patient_ddl
    assert "UUID" in case_ddl
    assert "JSON" in case_ddl
    assert "REFERENCES patients (id) ON DELETE CASCADE" in case_ddl


@pytest.mark.postgresql
def test_explicitly_configured_postgresql_service_is_reachable() -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("set TEST_DATABASE_URL to run the PostgreSQL service check")
    if not database_url.startswith("postgresql+psycopg://"):
        pytest.fail("TEST_DATABASE_URL must use the Psycopg PostgreSQL driver")

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT 1")) == 1
    finally:
        engine.dispose()
