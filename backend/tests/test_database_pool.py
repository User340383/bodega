"""Connection handling in app/database.py: NullPool by default, an optional pool (DB_POOL_SIZE),
and the guarantees a pooled connection needs: row format reset, clean state after a failed
transaction, recovery after the server drops a connection, and a bounded engine cache."""
import os

import psycopg
import pytest
from psycopg.rows import dict_row
from sqlalchemy.pool import NullPool, QueuePool

from app import database, repository


@pytest.fixture
def pooled(db, monkeypatch):
    """A fresh engine cache with a 2-connection pool, disposed afterwards."""
    monkeypatch.setattr(database, "_engines", {})
    monkeypatch.setenv("DB_POOL_SIZE", "2")
    monkeypatch.setenv("DB_POOL_OVERFLOW", "1")
    yield database.engine()
    for engine in database._engines.values():
        engine.dispose()


def backend_pid(conn):
    return conn.execute("SELECT pg_backend_pid()").fetchone()[0]


@pytest.mark.parametrize("size,overflow,expected", [("", "", NullPool), ("0", "5", NullPool), (" 4 ", "", QueuePool)])
def test_pool_settings(monkeypatch, size, overflow, expected):
    monkeypatch.setenv("DB_POOL_SIZE", size)
    monkeypatch.setenv("DB_POOL_OVERFLOW", overflow)
    options = database.pool_options()
    if expected is NullPool:
        assert options == {"poolclass": NullPool}
    else:
        assert options["pool_size"] == 4 and options["max_overflow"] == 0 and options["pool_pre_ping"] is True


@pytest.mark.parametrize("name,value", [("DB_POOL_SIZE", "-1"), ("DB_POOL_SIZE", "many"), ("DB_POOL_OVERFLOW", "1.5")])
def test_invalid_pool_settings_fail_clearly(monkeypatch, name, value):
    monkeypatch.setenv("DB_POOL_SIZE", "2")
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        database.pool_options()


def test_default_is_one_connection_per_transaction(db, monkeypatch):
    monkeypatch.setattr(database, "_engines", {})
    monkeypatch.delenv("DB_POOL_SIZE", raising=False)
    assert isinstance(database.engine().pool, NullPool)
    with database.connect() as first:
        pid = backend_pid(first)
    with database.connect() as second:
        assert backend_pid(second) != pid


def test_pooled_connections_are_reused_with_plain_rows(pooled):
    assert isinstance(pooled.pool, QueuePool) and pooled.pool.size() == 2
    with database.connect() as conn:
        conn.row_factory = dict_row  # As RecordRepository does.
        pid = conn.execute("SELECT pg_backend_pid() AS pid").fetchone()["pid"]
    with database.connect() as conn:
        assert backend_pid(conn) == pid  # Same connection, and tuple rows again (backend_pid indexes [0]).


def test_a_failed_transaction_returns_a_clean_connection(pooled):
    with pytest.raises(psycopg.errors.UndefinedTable):
        with database.connect() as conn:
            conn.execute("INSERT INTO owners(id) VALUES ('00000000-0000-4000-8000-000000000009')")
            conn.execute("SELECT * FROM no_such_table")
    with database.connect() as conn:  # Not "current transaction is aborted"; the insert was rolled back.
        assert conn.execute("SELECT count(*) FROM owners WHERE id='00000000-0000-4000-8000-000000000009'").fetchone() == (0,)
    assert repository.get_latest_baselines() == []  # Repository calls keep working on the pool.


def test_a_connection_dropped_by_the_server_is_replaced(pooled):
    with database.connect() as conn:
        pid = backend_pid(conn)
    # A separate connection outside the pool, as a database restart or idle timeout would.
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as killer:
        assert killer.execute("SELECT pg_terminate_backend(%s)", (pid,)).fetchone() == (True,)
    with database.connect() as conn:  # pool_pre_ping notices and reconnects.
        assert backend_pid(conn) != pid


def test_the_engine_cache_is_bounded_and_disposes_the_oldest(db, monkeypatch):
    disposed = []
    monkeypatch.setattr(database, "_engines", {})
    monkeypatch.setattr(database, "create_engine", lambda *a, **k: type("E", (), {"dispose": lambda self: disposed.append(1)})())
    for index in range(database.MAX_ENGINES + 2):
        monkeypatch.setenv("BODEGA_DB_SCHEMA", f"schema_{index}")
        database.engine()
    assert len(database._engines) == database.MAX_ENGINES and len(disposed) == 2
    monkeypatch.setenv("BODEGA_DB_SCHEMA", "schema_2")
    first = database.engine()
    assert database.engine() is first and list(database._engines)[-1][1] == "schema_2"  # Most recently used last.


def test_invalid_schema_names_are_refused(monkeypatch):
    monkeypatch.setenv("BODEGA_DB_SCHEMA", "public; DROP TABLE owners")
    with pytest.raises(ValueError, match="Invalid database schema"):
        database.schema()


@pytest.mark.parametrize("url", ["postgres://u:p@h/d", "postgresql://u:p@h/d", "postgresql+psycopg2://u:p@h/d"])
def test_render_and_compose_urls_use_the_psycopg_driver(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)
    assert database.database_url() == "postgresql+psycopg://u:p@h/d"
