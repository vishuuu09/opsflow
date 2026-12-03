"""Pytest configuration and fixtures for OpsFlow."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import pytest

from app.core.config import Settings
from app.core.database import Base, engine, get_db, SessionLocal
from sqlalchemy.orm import Session


@pytest.fixture(scope="function", autouse=True)
def setup_database():
    """Set up and tear down the test database for each test."""
    # Create all tables
    Base.metadata.create_all(bind=engine)
    yield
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