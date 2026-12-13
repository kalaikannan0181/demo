import os

os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-only-secret-key-that-is-not-used-in-production"
os.environ["COOKIE_SECURE"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.cache import catalog_cache
from app.core.circuit_breaker import circuits
from app.core.rate_limit import rate_limiter
from app.database.base import Base
from app.database.session import get_db
from app.main import app


@pytest.fixture()
def db():
    catalog_cache.invalidate_catalog()
    rate_limiter.reset_local()
    rate_limiter.clear_overrides() if hasattr(rate_limiter, "clear_overrides") else None
    circuits.reset_all()
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        catalog_cache.invalidate_catalog()
        rate_limiter.reset_local()
        circuits.reset_all()


@pytest.fixture()
def client(db):
    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
