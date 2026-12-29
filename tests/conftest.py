"""Shared isolated SQLite fixtures for portable API unit tests."""

from collections.abc import Generator

import pytest
from app.core.config import Settings, get_settings
from app.db.session import Base, get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from tests.auth_fixtures import PATIENT_HEADERS, PATIENT_TOKEN, PROFESSIONAL_ACCOUNTS


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Yield a fresh in-memory SQLite session with foreign keys enabled."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Yield an API client using only the isolated test database."""

    def override_database() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_database
    app.dependency_overrides[get_settings] = lambda: Settings(
        database_url="sqlite+pysqlite:///:memory:", inference_mode="mock",
        demo_patient_token=PATIENT_TOKEN,
        demo_professional_accounts=PROFESSIONAL_ACCOUNTS,
    )
    with TestClient(app, headers=PATIENT_HEADERS) as test_client:
        yield test_client
    app.dependency_overrides.clear()
