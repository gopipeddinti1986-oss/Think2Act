"""Vercel production build only. Never print database URLs or driver messages."""
import os
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text, create_engine
from sqlalchemy.engine import make_url


def upgrade():
    if os.getenv("VERCEL_ENV") != "production":
        raise RuntimeError("Production build required")
    from app.core.config import settings
    url = make_url(settings.DATABASE_URL)
    if url.get_backend_name() != "postgresql":
        raise ValueError("PostgreSQL required")
    url = url.set(drivername="postgresql+psycopg2").difference_update_query(["sslmode", "channel_binding"])
    import certifi
    engine = create_engine(url, connect_args={"sslmode":"verify-full", "sslrootcert":certifi.where(),
                                           "connect_timeout":15})
    cfg = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(cfg)
    with engine.begin() as conn:
        conn.execute(text("SET LOCAL lock_timeout = '15s'"))
        conn.execute(text("SELECT pg_advisory_xact_lock(649826130)"))
        names = set(inspect(conn).get_table_names())
        if names:
            if not {"alembic_version","tasks","users","goals","user_profiles"} <= names:
                print("Think2Act schema unrecognized. No changes applied.")
                raise RuntimeError()
            current = conn.scalar(text("SELECT version_num FROM alembic_version"))
            if not current or not scripts.get_revision(current):
                raise RuntimeError()
            print("Think2Act schema recognized",current)
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
        conn.execute(text("SELECT google_subject, session_version FROM users LIMIT 0"))
        conn.execute(text("SELECT job_preferences FROM user_profiles LIMIT 0"))
        print("Think2Act schema verified", scripts.get_current_head())


if __name__ == "__main__":
    try:
        upgrade()
    except Exception as exc:
        print("Think2Act migration check failed", type(exc).__name__, type(exc.__cause__).__name__)
        detail = str(exc).lower()
        for keyword in ("certificate verify failed", "password authentication failed", "could not translate host",
                        "connection refused", "timeout", "endpoint is disabled", "does not exist",
                        "already exists", "jwt_secret", "production requires", "invalid connection"):
            if keyword in detail:
                print("Database status", keyword)
        raise SystemExit(1) from None
