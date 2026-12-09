"""Pytest configuration and fixtures for OpsFlow."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

# Never let tests use a developer's .env or application database.
# The in-memory SQLite engine is shared by the app and fixtures during tests.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest

from app.core.config import Settings
from app.core.database import Base, engine, get_db, SessionLocal
from app.models.user import User  # noqa: F401
from app.main import app
from app.core.security import authorize_api_request
from sqlalchemy.orm import Session


@pytest.fixture(scope="function", autouse=True)
def setup_database():
    """Set up and tear down the test database for each test."""
    # Create all tables
    Base.metadata.create_all(bind=engine)
    # Existing endpoint tests focus on business behavior; auth behavior has dedicated tests.
    app.dependency_overrides[authorize_api_request] = lambda: None
    yield
    app.dependency_overrides.pop(authorize_api_request, None)
    # Drop all tables after test
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    """Create a fresh database session for each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def test_settings():
    """Provide test settings."""
    return Settings()