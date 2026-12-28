"""PostgreSQL-specific schema and optional connection integration checks."""

import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from math import sqrt
from uuid import uuid4

import pytest
from app.api import routes as api_routes
from app.api.routes import notification_events
from app.core.auth import DemoPrincipal
from app.models import (
    Assessment,
    CaseConsent,
    Facility,
    FacilityAvailability,
    KnowledgeSectionRecord,
    KnowledgeSourceRecord,
    NotificationRecord,
    Patient,
    PatientCase,
    Referral,
)
from app.models.enums import ClinicalUrgency, EvidenceModality
from app.services.multimodal.fusion import EvidenceObservation, ObservationState
from app.services.orchestration.workflow import build_case_workflow
from app.services.referral.facilities import MockRouter, match_facilities
from app.services.referral.lifecycle import accept_referral, create_referral
from app.services.retrieval.postgres import PostgresKnowledgeRepository
from langgraph.checkpoint.postgres import PostgresSaver
from sqlalchemy import create_engine, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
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
def test_knowledge_schema_uses_fixed_384_vector() -> None:
    ddl = str(CreateTable(KnowledgeSectionRecord.__table__).compile(dialect=postgresql.dialect()))
    assert "VECTOR(384)" in ddl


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


@pytest.mark.postgresql
def test_live_postgis_pgvector_and_constraints() -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("set TEST_DATABASE_URL to run the PostgreSQL extension check")
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            extensions = dict(
                connection.execute(
                    text(
                        "SELECT extname, extversion FROM pg_extension "
                        "WHERE extname IN ('postgis', 'vector')"
                    )
                ).all()
            )
            assert {"postgis", "vector"} <= set(extensions)
            spatial_order = (
                connection.execute(
                    text(
                        "WITH places(id, point) AS (VALUES "
                        "(1, ST_SetSRID(ST_MakePoint(0.01,0.01),4326)::geography), "
                        "(2, ST_SetSRID(ST_MakePoint(4,4),4326)::geography)) "
                        "SELECT id FROM places ORDER BY "
                        "ST_Distance(point, ST_SetSRID(ST_MakePoint(0,0),4326)::geography)"
                    )
                )
                .scalars()
                .all()
            )
            assert spatial_order == [1, 2]
            vector_dims = connection.scalar(text("SELECT vector_dims('[1,0,0]'::vector)"))
            assert vector_dims == 3
    finally:
        engine.dispose()


@pytest.mark.postgresql
def test_postgres_vector_repository_and_checkpoint_reopen() -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("set TEST_DATABASE_URL to run persistence/recovery checks")
    engine = create_engine(database_url, pool_pre_ping=True)
    source_id = uuid4()
    case_id = uuid4()
    connection_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    first = [1.0] + [0.0] * 383
    nearby = [0.99, sqrt(1 - 0.99**2)] + [0.0] * 382
    far = [0.0, 1.0] + [0.0] * 382
    try:
        with Session(engine) as session:
            repository = PostgresKnowledgeRepository(session)
            source = KnowledgeSourceRecord(
                id=source_id,
                title="Synthetic injury guidance",
                source_version="fixture-v1",
                license_identifier="synthetic",
                synthetic_fixture=True,
            )
            session.add(source)
            session.flush()
            repository.add_section(
                source=source,
                heading="Relevant synthetic passage",
                content="A synthetic description of wrist discomfort.",
                embedding=nearby,
            )
            repository.add_section(
                source=source,
                heading="Unrelated synthetic passage",
                content="A synthetic description of ankle discomfort.",
                embedding=far,
            )
            assert repository.nearest_sections(first, limit=2)[0].heading == (
                "Relevant synthetic passage"
            )
            session.commit()

        observation = EvidenceObservation(
            evidence_id=uuid4(),
            modality=EvidenceModality.TEXT,
            observation_type="patient_reported",
            value="synthetic right wrist discomfort",
            normalized_concept="reported_symptom",
            state=ObservationState.POSITIVE,
            supporting_source="synthetic fixture",
            model_identifier="fixture",
            model_revision="fixture-v1",
            limitations=["Synthetic checkpoint fixture."],
        ).model_dump(mode="json")
        config = {"configurable": {"thread_id": str(case_id)}}
        with PostgresSaver.from_conn_string(connection_url) as checkpointer:
            checkpointer.setup()
            graph = build_case_workflow(checkpointer=checkpointer)
            graph.invoke(
                {"case_id": str(case_id), "incoming_observations": [observation]},
                config,
            )
        with PostgresSaver.from_conn_string(connection_url) as restarted_checkpointer:
            restarted_checkpointer.setup()
            restarted_graph = build_case_workflow(checkpointer=restarted_checkpointer)
            recovered = restarted_graph.get_state(config)
            assert recovered.values["case_id"] == str(case_id)
            assert recovered.values["observations"][0]["value"] == (
                "synthetic right wrist discomfort"
            )
    finally:
        with Session(engine) as cleanup:
            cleanup.query(KnowledgeSourceRecord).filter_by(id=source_id).delete()
            cleanup.commit()
        engine.dispose()


@pytest.mark.postgresql
def test_facility_matching_uses_live_postgis_radius() -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("set TEST_DATABASE_URL to run the PostGIS facility search")
    engine = create_engine(database_url, pool_pre_ping=True)
    marker = f"synthetic-postgis-{uuid4()}"
    try:
        with Session(engine) as session:
            session.add_all(
                [
                    Facility(
                        external_id=f"{marker}-near",
                        name="Fictional near clinic",
                        facility_type="clinic",
                        latitude=6.5244,
                        longitude=3.3792,
                        address="synthetic",
                        capabilities={"first_aid": "confirmed"},
                        emergency_services="simulated",
                        availability=FacilityAvailability.UNKNOWN,
                        data_source="synthetic fixture",
                        is_simulated=True,
                    ),
                    Facility(
                        external_id=f"{marker}-far",
                        name="Fictional distant clinic",
                        facility_type="clinic",
                        latitude=7.5,
                        longitude=4.5,
                        address="synthetic",
                        capabilities={"first_aid": "confirmed"},
                        emergency_services="simulated",
                        availability=FacilityAvailability.AVAILABLE,
                        data_source="synthetic fixture",
                        is_simulated=True,
                    ),
                ]
            )
            session.commit()
            matches = match_facilities(
                session,
                origin=(3.379, 6.524),
                required_capabilities={"first_aid"},
                consented=True,
                synthetic_location=True,
                requirements_authorized=True,
                router=MockRouter(),
                radius_meters=5_000,
            )
            matched_ids = {match.facility.external_id for match in matches}
            assert f"{marker}-near" in matched_ids
            assert f"{marker}-far" not in matched_ids
    finally:
        with Session(engine) as cleanup:
            cleanup.query(Facility).filter(Facility.external_id.like(f"{marker}%")).delete()
            cleanup.commit()
        engine.dispose()


@pytest.mark.postgresql
def test_concurrent_referral_acceptance_has_one_winner() -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("set TEST_DATABASE_URL to run concurrent referral checks")
    engine = create_engine(database_url, pool_pre_ping=True, pool_size=4, max_overflow=0)
    marker = f"synthetic-race-{uuid4()}"
    case_id = uuid4()
    try:
        with Session(engine) as session:
            patient = Patient(
                anonymized_demo_identifier=marker,
                demo_account_id="patient-demo",
                preferred_language="en",
            )
            session.add(patient)
            session.flush()
            case = PatientCase(
                id=case_id,
                patient_id=patient.id,
                original_patient_complaint="Synthetic concurrency fixture",
                language="en",
            )
            first_facility = Facility(
                external_id=f"{marker}-a",
                name="Fictional concurrency A",
                facility_type="clinic",
                latitude=6.5,
                longitude=3.4,
                address="synthetic",
                capabilities={},
                emergency_services="simulated",
                availability=FacilityAvailability.UNKNOWN,
                data_source="synthetic fixture",
                is_simulated=True,
            )
            second_facility = Facility(
                external_id=f"{marker}-b",
                name="Fictional concurrency B",
                facility_type="clinic",
                latitude=6.51,
                longitude=3.41,
                address="synthetic",
                capabilities={},
                emergency_services="simulated",
                availability=FacilityAvailability.UNKNOWN,
                data_source="synthetic fixture",
                is_simulated=True,
            )
            session.add_all([case, first_facility, second_facility])
            session.flush()
            # Explicit synthetic clinician-reviewed urgency is required before
            # the referral lifecycle can be exercised.
            case.assessment = Assessment(clinical_urgency=ClinicalUrgency.URGENT)
            session.add(
                CaseConsent(
                    case_id=case.id,
                    patient_account_id="patient-demo",
                    share_case_details=True,
                    share_location=True,
                    latitude=6.5,
                    longitude=3.4,
                )
            )
            first = create_referral(
                session,
                case=case,
                facility=first_facility,
                actor_id="patient-demo",
                idempotency_key=f"{marker}-r1",
            )
            second = create_referral(
                session,
                case=case,
                facility=second_facility,
                actor_id="patient-demo",
                idempotency_key=f"{marker}-r2",
            )
            first_id, second_id = first.id, second.id
            first_facility_id, second_facility_id = first_facility.id, second_facility.id
            session.commit()

        def accept(referral_id, facility_id) -> bool:
            try:
                with Session(engine) as session:
                    accept_referral(session, referral_id=referral_id, facility_id=facility_id)
                    session.commit()
                return True
            except (ValueError, IntegrityError):
                return False

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(
                workers.map(accept, [first_id, second_id], [first_facility_id, second_facility_id])
            )
        assert sum(results) == 1
        with Session(engine) as session:
            accepted = session.query(Referral).filter_by(case_id=case_id, status="accepted").count()
            assert accepted == 1
    finally:
        with Session(engine) as cleanup:
            cleanup.query(PatientCase).filter_by(id=case_id).delete()
            cleanup.query(Facility).filter(Facility.external_id.like(f"{marker}%")).delete()
            cleanup.query(Patient).filter_by(anonymized_demo_identifier=marker).delete()
            cleanup.commit()
        engine.dispose()


@pytest.mark.postgresql
def test_sse_last_event_id_recovers_only_later_scoped_events(monkeypatch) -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("set TEST_DATABASE_URL to run SSE replay checks")
    engine = create_engine(database_url, pool_pre_ping=True)
    monkeypatch.setattr(api_routes, "SessionLocal", sessionmaker(bind=engine))
    event_key = f"synthetic-sse-{uuid4()}"
    try:
        with Session(engine) as session:
            before = NotificationRecord(
                event_id=uuid4(),
                recipient_role="patient",
                recipient_id="patient-demo",
                event_type=event_key,
                payload={"demonstration": True},
                simulated=True,
            )
            session.add(before)
            session.flush()
            cursor = before.sequence
            after = NotificationRecord(
                event_id=uuid4(),
                recipient_role="patient",
                recipient_id="patient-demo",
                event_type=event_key,
                payload={"event": "after-cursor"},
                simulated=True,
            )
            other_scope = NotificationRecord(
                event_id=uuid4(),
                recipient_role="facility",
                recipient_id="other-demo-facility",
                event_type=event_key,
                payload={"event": "must-not-leak"},
                simulated=True,
            )
            session.add_all([after, other_scope])
            session.flush()
            after_sequence = after.sequence
            session.commit()

        response = notification_events(DemoPrincipal("patient-demo", "patient"), str(cursor))

        async def read_first_event() -> bytes:
            return await anext(response.body_iterator)

        frame = asyncio.run(read_first_event())
        if isinstance(frame, bytes):
            frame = frame.decode()
        assert f"id: {after_sequence}" in frame
        assert "after-cursor" in frame
        assert "must-not-leak" not in frame
    finally:
        with Session(engine) as cleanup:
            cleanup.query(NotificationRecord).filter(
                NotificationRecord.event_type == event_key
            ).delete()
            cleanup.commit()
        engine.dispose()
