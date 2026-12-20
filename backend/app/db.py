"""
ILLAM Backend - Persistent SQLite Database Layer
backend/app/db.py

Uses Python stdlib sqlite3 with WAL mode, foreign keys, versioned schema
migrations, and indexes. Path is configurable via ILLAM_DB_PATH so tests
can use isolated temporary databases while local dev persists to
backend/data/illam.db across server restarts.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = str(Path(__file__).resolve().parent.parent / "data" / "illam.db")
_db_lock = threading.RLock()


def get_db_path() -> str:
    return os.environ.get("ILLAM_DB_PATH", DEFAULT_DB_PATH)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def get_conn(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    with _db_lock:
        conn = _connect(db_path)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def dumps(value: Any) -> str:
    return json.dumps(value, default=str)


def loads(raw: str | None, fallback: Any = None) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return fallback


SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('customer','engineer','labour','supplier','admin')),
    phone TEXT DEFAULT '',
    city TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id TEXT PRIMARY KEY,
    user_id TEXT,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT,
    details_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_logs(entity_type, entity_id);

CREATE TABLE IF NOT EXISTS notifications (
    notification_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    link TEXT DEFAULT '',
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read);

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    business_name TEXT NOT NULL,
    contact_info TEXT DEFAULT '',
    payload_json TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_suppliers_owner ON suppliers(owner_user_id);

CREATE TABLE IF NOT EXISTS engineers (
    engineer_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    full_name TEXT NOT NULL,
    contact_info TEXT DEFAULT '',
    payload_json TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_engineers_owner ON engineers(owner_user_id);

CREATE TABLE IF NOT EXISTS labour_teams (
    team_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    team_name TEXT NOT NULL,
    contact_info TEXT DEFAULT '',
    payload_json TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_labour_owner ON labour_teams(owner_user_id);

CREATE TABLE IF NOT EXISTS resource_requests (
    request_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_requests_project ON resource_requests(project_id);
CREATE INDEX IF NOT EXISTS idx_requests_resource ON resource_requests(resource_type, resource_id);

CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_projects_owner ON projects(owner_user_id);

CREATE TABLE IF NOT EXISTS construction_stages (
    stage_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    sequence_order INTEGER NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_stages_project ON construction_stages(project_id, sequence_order);

CREATE TABLE IF NOT EXISTS stage_assignments (
    assignment_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    stage_id TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assignments_project ON stage_assignments(project_id);
CREATE INDEX IF NOT EXISTS idx_assignments_resource ON stage_assignments(resource_id, status);

CREATE TABLE IF NOT EXISTS house_designs (
    design_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    style TEXT NOT NULL,
    land_area_sqft REAL,
    built_up_sqft REAL,
    floors INTEGER NOT NULL DEFAULT 1,
    bedrooms INTEGER NOT NULL DEFAULT 0,
    bathrooms INTEGER NOT NULL DEFAULT 0,
    parking INTEGER NOT NULL DEFAULT 0,
    balcony INTEGER NOT NULL DEFAULT 0,
    layout_json TEXT NOT NULL DEFAULT '{}',
    exterior_json TEXT NOT NULL DEFAULT '{}',
    estimated_cost REAL,
    is_favorite INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK(status IN ('Draft','Approved','Superseded')),
    approved_by TEXT,
    approved_at TEXT,
    parent_version_id TEXT,
    revision_note TEXT DEFAULT '',
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_designs_project ON house_designs(project_id, version_number);

CREATE TABLE IF NOT EXISTS material_orders (
    order_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    supplier_id TEXT NOT NULL,
    material_name TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    unit_price REAL,
    transport_cost REAL DEFAULT 0,
    estimated_total REAL,
    referral_fee_pct REAL DEFAULT 0,
    referral_fee_amount REAL DEFAULT 0,
    status TEXT NOT NULL,
    delivery_notes TEXT DEFAULT '',
    confirmed_quantity REAL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_project ON material_orders(project_id);
CREATE INDEX IF NOT EXISTS idx_orders_supplier ON material_orders(supplier_id);

CREATE TABLE IF NOT EXISTS progress_updates (
    update_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    stage_id TEXT,
    author_id TEXT NOT NULL,
    author_role TEXT NOT NULL,
    report_date TEXT NOT NULL,
    summary TEXT NOT NULL,
    completed_activities TEXT DEFAULT '',
    pending_activities TEXT DEFAULT '',
    labour_count INTEGER DEFAULT 0,
    attendance_notes TEXT DEFAULT '',
    materials_used TEXT DEFAULT '',
    daily_expense REAL DEFAULT 0,
    photo_url TEXT,
    design_deviation_notes TEXT DEFAULT '',
    measured_value TEXT DEFAULT '',
    engineer_verified INTEGER NOT NULL DEFAULT 0,
    is_significant_deviation INTEGER NOT NULL DEFAULT 0,
    customer_acknowledged INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_progress_project ON progress_updates(project_id, report_date);

CREATE TABLE IF NOT EXISTS expenses (
    expense_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    stage_id TEXT,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    amount REAL NOT NULL,
    expense_date TEXT NOT NULL,
    recorded_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_expenses_project ON expenses(project_id);

CREATE TABLE IF NOT EXISTS reviews (
    review_id TEXT PRIMARY KEY,
    target_type TEXT NOT NULL CHECK(target_type IN ('engineer','labour_team','supplier')),
    target_id TEXT NOT NULL,
    project_id TEXT,
    reviewer_id TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
    comment TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reviews_target ON reviews(target_type, target_id);
"""


def init_db(db_path: str | None = None) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA_V1)
        row = conn.execute("SELECT version FROM schema_migrations WHERE version = 1").fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (1, utc_now_iso()),
            )


def log_audit(
    user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict | None = None,
    db_path: str | None = None,
) -> None:
    import uuid

    with get_conn(db_path) as conn:
        conn.execute(
            """INSERT INTO audit_logs (log_id, user_id, action, entity_type, entity_id, details_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), user_id, action, entity_type, entity_id, dumps(details or {}), utc_now_iso()),
        )


def create_notification(
    user_id: str,
    title: str,
    message: str,
    link: str = "",
    db_path: str | None = None,
) -> None:
    import uuid

    with get_conn(db_path) as conn:
        # Only create notification if recipient user exists
        exists = conn.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not exists:
            return
        conn.execute(
            """INSERT INTO notifications (notification_id, user_id, title, message, link, is_read, created_at)
               VALUES (?, ?, ?, ?, ?, 0, ?)""",
            (str(uuid.uuid4()), user_id, title, message, link, utc_now_iso()),
        )
