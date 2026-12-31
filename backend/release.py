"""Vercel production build only. Never print database URLs or driver messages."""
import os
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text, create_engine
from sqlalchemy.engine import make_url


def legacy_revision(conn, names):
    """Accept only exact column matches for known unversioned Think2Act installations."""
    from app.models import Base
    expected = {t.name:set(t.columns.keys()) for t in Base.metadata.sorted_tables}
    found = names.intersection(expected)
    print("Think2Act schema coverage",len(found),"of",len(expected),"tables")
    print("Missing Think2Act tables", sorted(set(expected)-found))
    if len(found) < len(expected)-1:
        return None
    inspector = inspect(conn)
    actual = {name:{c["name"] for c in inspector.get_columns(name)} for name in found}
    if conn.dialect.name == "postgresql":
        from sqlalchemy import Uuid
        if any(not isinstance(c["type"], Uuid) for name in found
               for c in inspector.get_columns(name) if c["name"] == "id"):
            print("Incompatible primary key types")
            return None
    revisions = [
        ("018_career", {"user_profiles":["job_preferences"],"resumes":["job_id"],"interview_sessions":["job_id"]}),
        ("017_connections", {"users":["connection_vault","google_subject"],"user_profiles":["automation"]}),
        ("016_coaching", {"user_profiles":["coach"]}),
        ("015_execution", {"tasks":["parent_id","recurrence","milestone"],"decisions":["chosen_option_id","outcome","review_date"]}),
        ("014_career_accounts", {"users":["session_version","reset_digest","reset_until"],"job_postings":["user_id","source_url"],"job_applications":["follow_up_at"]}),
        ("013_learning_tasks", {"learning_path_items":["task_id"]}),
        ("012_task_source", {"tasks":["source"]}),
        ("011_user_availability_and_activity", {"user_profiles":["experience_level","work_start_time","work_end_time","preferred_sprint_minutes","notification_preferences"]}),
        ("010_settings_fields", {"user_profiles":["target_role","target_companies","career_mode","github_handle","linkedin_profile_url","leetcode_username"],"tasks":["dependencies"]}),
        ("009_milestone9_decisions", {}),
    ]
    for revision, changes in revisions:
        if revision == "010_settings_fields":
            expected.pop("activity_events")
        if actual == expected:
            return revision
        for table, columns in changes.items():
            expected[table].difference_update(columns)
    for name in sorted(found & expected.keys()):
        if actual[name] != expected[name]:
            print("Schema differences",name,sorted(expected[name]-actual[name]),len(actual[name]-expected[name]))
    return None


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
        cfg.attributes["connection"] = conn
        if names and "alembic_version" not in names:
            legacy = legacy_revision(conn,names)
            if not legacy:
                raise RuntimeError("Unknown schema")
            print("Think2Act schema matched",legacy)
            conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(128) PRIMARY KEY)"))
            command.stamp(cfg,legacy)
        elif names:
            if not {"tasks","users","goals","user_profiles"} <= names:
                print("Think2Act schema unrecognized. No changes applied.", sorted(names & {"tasks","users","goals","user_profiles"}))
                raise RuntimeError()
            current = conn.scalar(text("SELECT version_num FROM alembic_version"))
            if not current or not scripts.get_revision(current):
                raise RuntimeError()
            print("Think2Act schema recognized",current)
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
