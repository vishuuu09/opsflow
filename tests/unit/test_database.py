"""Unit tests for database engine and session lifecycle."""

import pytest
from sqlalchemy.pool import QueuePool, StaticPool

from app.core import database


def test_file_sqlite_engine_uses_configured_queue_pool():
    test_engine = database.build_engine("sqlite:///./test_pooling.db")
    try:
        assert isinstance(test_engine.pool, QueuePool)
        assert test_engine.pool.size() == database.settings.DB_POOL_SIZE
        assert test_engine.pool._max_overflow == database.settings.DB_MAX_OVERFLOW
        assert test_engine.pool._timeout == database.settings.DB_POOL_TIMEOUT
    finally:
        test_engine.dispose()


def test_in_memory_sqlite_engine_uses_static_pool():
    test_engine = database.build_engine("sqlite:///:memory:")
    try:
        assert isinstance(test_engine.pool, StaticPool)
        with test_engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT 1").scalar_one() == 1
    finally:
        test_engine.dispose()


def test_get_db_rolls_back_when_request_fails(monkeypatch):
    class FakeSession:
        def __init__(self):
            self.rolled_back = False
            self.closed = False

        def rollback(self):
            self.rolled_back = True

        def close(self):
            self.closed = True

    fake_session = FakeSession()
    monkeypatch.setattr(database, "SessionLocal", lambda: fake_session)
    dependency = database.get_db()

    assert next(dependency) is fake_session
    with pytest.raises(RuntimeError, match="request failed"):
        dependency.throw(RuntimeError("request failed"))

    assert fake_session.rolled_back is True
    assert fake_session.closed is True


def test_get_db_closes_session_after_success(monkeypatch):
    class FakeSession:
        def __init__(self):
            self.rolled_back = False
            self.closed = False

        def rollback(self):
            self.rolled_back = True

        def close(self):
            self.closed = True

    fake_session = FakeSession()
    monkeypatch.setattr(database, "SessionLocal", lambda: fake_session)
    dependency = database.get_db()

    assert next(dependency) is fake_session
    with pytest.raises(StopIteration):
        next(dependency)

    assert fake_session.closed is True
    assert fake_session.rolled_back is False
