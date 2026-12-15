"""Alembic migrations: upgrade/downgrade, legacy-table guard, and model/schema drift.

Always runs on SQLite; also on Postgres when TEST_POSTGRES_URL is set (CI does).
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlmodel import Session, SQLModel

from app.db.models import Assessment, Identity, User

ROOT = Path(__file__).resolve().parents[2]
NEW_TABLES = {"users", "identities", "magic_links", "refresh_tokens", "assessments"}
LEGACY = ("refreshtoken", "assessment", "profile", "user")


def _urls(tmp_path):
    urls = [f"sqlite:///{tmp_path / 'm.db'}"]
    if os.environ.get("TEST_POSTGRES_URL"):
        urls.append(os.environ["TEST_POSTGRES_URL"])
    return urls


@pytest.fixture(params=["sqlite", "postgres"])
def db_url(request, tmp_path):
    urls = _urls(tmp_path)
    if request.param == "postgres":
        if len(urls) < 2:
            pytest.skip("TEST_POSTGRES_URL not set")
        url = urls[1]
    else:
        url = urls[0]
    engine = sa.create_engine(url)
    _wipe(engine)
    yield url
    _wipe(engine)
    engine.dispose()


def _wipe(engine):
    with engine.begin() as conn:
        insp = sa.inspect(conn)
        suffix = " CASCADE" if conn.dialect.name == "postgresql" else ""
        for name in insp.get_table_names():
            conn.execute(sa.text(f'DROP TABLE IF EXISTS "{name}"{suffix}'))


def _cfg(monkeypatch, url) -> Config:
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", url)
    return Config(str(ROOT / "alembic.ini"))


def _legacy_schema(engine, rows: bool):
    with engine.begin() as conn:
        conn.execute(sa.text('CREATE TABLE "user" (id INTEGER PRIMARY KEY, email TEXT)'))
        conn.execute(sa.text('CREATE TABLE "profile" (id INTEGER PRIMARY KEY)'))
        conn.execute(
            sa.text('CREATE TABLE "assessment" (id INTEGER PRIMARY KEY, self_report TEXT)')
        )
        conn.execute(sa.text('CREATE TABLE "refreshtoken" (id INTEGER PRIMARY KEY)'))
        if rows:
            conn.execute(sa.text("INSERT INTO \"user\" (id, email) VALUES (1, 'a@b.c')"))


def test_upgrade_creates_tables_and_downgrade_removes_them(db_url, monkeypatch):
    cfg = _cfg(monkeypatch, db_url)
    command.upgrade(cfg, "head")
    engine = sa.create_engine(db_url)
    assert NEW_TABLES <= set(sa.inspect(engine).get_table_names())
    command.downgrade(cfg, "base")
    assert not NEW_TABLES & set(sa.inspect(engine).get_table_names())


def test_models_match_migrated_schema(db_url, monkeypatch):
    command.upgrade(_cfg(monkeypatch, db_url), "head")
    engine = sa.create_engine(db_url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), SQLModel.metadata)
    assert diff == [], f"models and migrations drifted: {diff}"


def test_empty_legacy_tables_are_dropped(db_url, monkeypatch):
    engine = sa.create_engine(db_url)
    _legacy_schema(engine, rows=False)
    command.upgrade(_cfg(monkeypatch, db_url), "head")
    names = set(sa.inspect(engine).get_table_names())
    assert not names & set(LEGACY)
    assert NEW_TABLES <= names


def test_legacy_tables_with_data_block_the_migration(db_url, monkeypatch):
    engine = sa.create_engine(db_url)
    _legacy_schema(engine, rows=True)
    with pytest.raises(RuntimeError, match="refusing to drop"):
        command.upgrade(_cfg(monkeypatch, db_url), "head")
    assert "user" in sa.inspect(engine).get_table_names()
    assert "users" not in sa.inspect(engine).get_table_names()


def test_deleting_a_user_cascades(db_url, monkeypatch):
    command.upgrade(_cfg(monkeypatch, db_url), "head")
    engine = sa.create_engine(db_url)
    if engine.dialect.name == "sqlite":

        @sa.event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _):
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

    with Session(engine) as s:
        user = User(email="a@b.c")
        s.add(user)
        s.flush()
        s.add(Identity(user_id=user.id, provider="email", subject="a@b.c"))
        s.add(
            Assessment(
                user_id=user.id,
                taken_at=date(2026, 1, 1),
                scorecard_role="senior_qa",
                overall_band="Meets",
                result={"k": 1},
            )
        )
        s.commit()
        s.execute(sa.delete(User).where(User.id == user.id))
        s.commit()
        assert s.exec(sa.select(sa.func.count()).select_from(Identity)).scalar() == 0
        assert s.exec(sa.select(sa.func.count()).select_from(Assessment)).scalar() == 0
