import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from testcontainers.postgres import PostgresContainer

from app.main import create_app
from app.api.deps import get_db
from app.db.base import Base


@pytest.fixture(scope="session")
def pg_url():
    with PostgresContainer("postgres:16-alpine") as pg:
        # testcontainers returns psycopg2-style url; adapt for psycopg3+sqlalchemy
        url = pg.get_connection_url()
        url = url.replace("postgresql://", "postgresql+psycopg://")
        yield url


@pytest.fixture(scope="session")
def engine(pg_url):
    engine_ = create_engine(pg_url, pool_pre_ping=True)
    Base.metadata.create_all(engine_)
    yield engine_
    Base.metadata.drop_all(engine_)
    engine_.dispose()


@pytest.fixture()
def db_session(engine):
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session):
    app = create_app()

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)