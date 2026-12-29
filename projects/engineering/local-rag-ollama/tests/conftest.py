"""B1 共享测试基建：临时 V2 库、可注入时钟、bootstrap admin 与 actor 工厂。"""

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

os.environ["LAB_BCRYPT_ROUNDS"] = "4"

ROOT = Path(__file__).resolve().parent.parent
V2_SQL = ROOT / "docs" / "v2-storage.sql"
DEFAULT_PASSWORD = "Passw0rd!2026"


def connect_db(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA recursive_triggers=ON")
    return db


class FakeClock:
    """可注入 UTC 时钟，供锁定 15 分钟边界测试使用。"""

    def __init__(self, start=None):
        self.current = start or datetime(
            2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc
        )

    def __call__(self):
        return self.current

    def now(self):
        return self.current

    def advance(self, **kwargs):
        self.current = self.current + timedelta(**kwargs)
        return self.current

    def set(self, value):
        if isinstance(value, str):
            from lab.audit import parse_utc

            value = parse_utc(value)
        self.current = value
        return self.current


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def v2_path(tmp_path):
    path = tmp_path / "lab.db"
    db = sqlite3.connect(path)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA recursive_triggers=ON")
        db.executescript(V2_SQL.read_text(encoding="utf-8"))
    finally:
        db.close()
    return path


@pytest.fixture
def db(v2_path):
    conn = connect_db(v2_path)
    yield conn
    conn.close()


@pytest.fixture
def connect_v2(v2_path):
    conns = []

    def factory():
        conn = connect_db(v2_path)
        conns.append(conn)
        return conn

    yield factory
    for conn in conns:
        conn.close()


@pytest.fixture
def admin_user(db, clock):
    from lab.auth import bootstrap_admin

    return bootstrap_admin(db, "root_admin", DEFAULT_PASSWORD, clock=clock)


@pytest.fixture
def admin_actor(admin_user):
    from lab.permissions import Actor

    return Actor(
        admin_user["id"],
        admin_user["username"],
        admin_user["role"],
        admin_user["session_version"],
    )


@pytest.fixture
def make_actor(db, admin_actor, clock):
    from lab.auth import create_user
    from lab.permissions import Actor

    counter = {"n": 0}

    def factory(role="operator", username=None, password=DEFAULT_PASSWORD):
        counter["n"] += 1
        name = username or f"{role}_{counter['n']}"
        user = create_user(db, admin_actor, name, password, role, clock=clock)
        return Actor(
            user["id"],
            user["username"],
            user["role"],
            user["session_version"],
        )

    return factory
