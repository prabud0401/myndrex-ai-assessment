from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Sequence

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "waha_erp.db"

_PG_POOL: Any = None
_PG_POOL_URL: str | None = None
_PG_POOL_LOCK = threading.Lock()


def get_database_url() -> str | None:
    url = os.environ.get("DATABASE_URL", "").strip()
    if url.startswith("postgres://") or url.startswith("postgresql://"):
        return url
    return None


def get_database_backend() -> str:
    return "postgresql" if get_database_url() else "sqlite"


def get_db_path() -> Path:
    configured = os.environ.get("DATABASE_PATH")
    if configured:
        p = Path(configured)
        return p if p.is_absolute() else (BASE_DIR / p)
    return DEFAULT_DB_PATH


def _get_pg_pool(pg_url: str) -> Any:
    global _PG_POOL, _PG_POOL_URL
    if _PG_POOL is not None and _PG_POOL_URL == pg_url:
        return _PG_POOL
    with _PG_POOL_LOCK:
        if _PG_POOL is not None and _PG_POOL_URL == pg_url:
            return _PG_POOL
        if _PG_POOL is not None:
            try:
                _PG_POOL.close()
            except Exception:
                pass
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        _PG_POOL = ConnectionPool(
            conninfo=pg_url,
            min_size=1,
            max_size=8,
            kwargs={"row_factory": dict_row},
            open=True,
        )
        _PG_POOL_URL = pg_url
        return _PG_POOL


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('Owner', 'PropertyManager')),
        phone TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS buildings (
        building_id TEXT PRIMARY KEY,
        code TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        district TEXT NOT NULL,
        floors_count INTEGER NOT NULL,
        total_rooms INTEGER NOT NULL,
        manager_id TEXT NOT NULL REFERENCES users(user_id),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rooms (
        room_id TEXT PRIMARY KEY,
        building_id TEXT NOT NULL REFERENCES buildings(building_id),
        room_number TEXT NOT NULL,
        floor_number INTEGER NOT NULL,
        room_type TEXT NOT NULL CHECK (room_type IN ('Studio', '1BR', '2BR')),
        monthly_rent_aed DOUBLE PRECISION NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('Available', 'Occupied', 'Reserved', 'Under maintenance')),
        UNIQUE(building_id, room_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS tenants (
        tenant_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        nationality TEXT NOT NULL,
        id_reference TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rental_agreements (
        agreement_id TEXT PRIMARY KEY,
        building_id TEXT NOT NULL REFERENCES buildings(building_id),
        room_id TEXT NOT NULL REFERENCES rooms(room_id),
        tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
        monthly_rent_aed DOUBLE PRECISION NOT NULL,
        payment_frequency TEXT NOT NULL CHECK (payment_frequency IN ('Monthly', 'Quarterly', 'Semi-Annual', 'Annual')),
        security_deposit_aed DOUBLE PRECISION NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('Active', 'Ended', 'Terminated')),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_lease_per_room
    ON rental_agreements(room_id)
    WHERE status = 'Active'
    """,
    """
    CREATE TABLE IF NOT EXISTS rent_invoices (
        invoice_id TEXT PRIMARY KEY,
        agreement_id TEXT NOT NULL REFERENCES rental_agreements(agreement_id),
        building_id TEXT NOT NULL REFERENCES buildings(building_id),
        room_id TEXT NOT NULL REFERENCES rooms(room_id),
        tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
        billing_month TEXT NOT NULL,
        due_date TEXT NOT NULL,
        expected_amount_aed DOUBLE PRECISION NOT NULL,
        paid_amount_aed DOUBLE PRECISION NOT NULL DEFAULT 0.0,
        status TEXT NOT NULL CHECK (status IN ('Paid', 'Partial', 'Overdue', 'Pending')),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS payments (
        payment_id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES rent_invoices(invoice_id),
        building_id TEXT NOT NULL REFERENCES buildings(building_id),
        tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
        amount_aed DOUBLE PRECISION NOT NULL,
        payment_method TEXT NOT NULL,
        reference_no TEXT NOT NULL,
        recorded_by TEXT NOT NULL REFERENCES users(user_id),
        paid_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS expenses (
        expense_id TEXT PRIMARY KEY,
        building_id TEXT NOT NULL REFERENCES buildings(building_id),
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        amount_aed DOUBLE PRECISION NOT NULL,
        expense_date TEXT NOT NULL,
        maintenance_id TEXT,
        recorded_by TEXT NOT NULL REFERENCES users(user_id),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS maintenance_requests (
        ticket_id TEXT PRIMARY KEY,
        building_id TEXT NOT NULL REFERENCES buildings(building_id),
        room_id TEXT NOT NULL REFERENCES rooms(room_id),
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT NOT NULL,
        assigned_to TEXT NOT NULL,
        priority TEXT NOT NULL CHECK (priority IN ('Low', 'Medium', 'High', 'Urgent')),
        status TEXT NOT NULL CHECK (status IN ('Open', 'In Progress', 'Completed')),
        mark_room_unavailable INTEGER NOT NULL DEFAULT 0,
        estimated_cost_aed DOUBLE PRECISION NOT NULL DEFAULT 0.0,
        actual_cost_aed DOUBLE PRECISION,
        created_by TEXT NOT NULL REFERENCES users(user_id),
        created_at TEXT NOT NULL,
        completed_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        log_id TEXT PRIMARY KEY,
        actor_id TEXT NOT NULL,
        actor_name TEXT NOT NULL,
        actor_role TEXT NOT NULL,
        action TEXT NOT NULL,
        entity_type TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        building_id TEXT,
        summary TEXT NOT NULL,
        details_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_buildings_manager ON buildings(manager_id)",
    "CREATE INDEX IF NOT EXISTS idx_rooms_bld_floor_status ON rooms(building_id, floor_number, status)",
    "CREATE INDEX IF NOT EXISTS idx_rooms_bld_num ON rooms(building_id, room_number)",
    "CREATE INDEX IF NOT EXISTS idx_agreements_bld_status ON rental_agreements(building_id, status, end_date)",
    "CREATE INDEX IF NOT EXISTS idx_invoices_bld_status ON rent_invoices(building_id, status, due_date)",
    "CREATE INDEX IF NOT EXISTS idx_payments_bld ON payments(building_id, paid_at)",
    "CREATE INDEX IF NOT EXISTS idx_expenses_bld ON expenses(building_id, expense_date)",
    "CREATE INDEX IF NOT EXISTS idx_maint_bld_status ON maintenance_requests(building_id, status, priority)",
    "CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at)",
    "CREATE INDEX IF NOT EXISTS idx_audit_building ON audit_logs(building_id, created_at)",
]


class DBConnection:
    """Uniform SQLite & PostgreSQL adapter with connection pooling and fast bulk_insert."""

    def __init__(self, raw_conn: Any, backend: str) -> None:
        self._conn = raw_conn
        self.backend = backend

    def _adapt_sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.backend == "postgresql" else sql

    def execute(self, sql: str, params: Any = None) -> Any:
        adapted = self._adapt_sql(sql)
        if self.backend == "postgresql":
            cur = self._conn.cursor()
            if params is None:
                cur.execute(adapted)
            else:
                cur.execute(adapted, params)
            return cur
        if params is None:
            return self._conn.execute(adapted)
        return self._conn.execute(adapted, params)

    def bulk_insert(
        self, table: str, columns: Sequence[str], rows: Sequence[tuple[Any, ...]]
    ) -> None:
        if not rows:
            return
        cols_csv = ", ".join(columns)
        if self.backend == "postgresql":
            cur = self._conn.cursor()
            with cur.copy(f"COPY {table} ({cols_csv}) FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(row)
        else:
            placeholders = ", ".join("?" for _ in columns)
            self._conn.executemany(
                f"INSERT INTO {table} ({cols_csv}) VALUES ({placeholders})",
                rows,
            )


@contextmanager
def get_connection() -> Iterator[DBConnection]:
    pg_url = get_database_url()
    if pg_url:
        pool = _get_pg_pool(pg_url)
        with pool.connection() as raw:
            wrapped = DBConnection(raw, "postgresql")
            try:
                yield wrapped
                raw.commit()
            except Exception:
                raw.rollback()
                raise
        return

    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    raw_sq = sqlite3.connect(str(db_path))
    raw_sq.row_factory = sqlite3.Row
    raw_sq.execute("PRAGMA foreign_keys = ON;")
    raw_sq.execute("PRAGMA journal_mode = WAL;")
    wrapped = DBConnection(raw_sq, "sqlite")
    try:
        yield wrapped
        raw_sq.commit()
    except Exception:
        raw_sq.rollback()
        raise
    finally:
        raw_sq.close()


def init_db() -> None:
    with get_connection() as conn:
        for stmt in SCHEMA_STATEMENTS:
            conn.execute(stmt)


def reset_db() -> None:
    if get_database_url():
        with get_connection() as conn:
            for tbl in (
                "audit_logs",
                "maintenance_requests",
                "expenses",
                "payments",
                "rent_invoices",
                "rental_agreements",
                "tenants",
                "rooms",
                "buildings",
                "users",
            ):
                conn.execute(f"DROP TABLE IF EXISTS {tbl} CASCADE")
        init_db()
        return

    db_path = get_db_path()
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.unlink()
    init_db()
