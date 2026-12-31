from sqlalchemy import create_engine, inspect, text
from app.models import Base
from release import legacy_revision


def test_legacy_recognition():
    with create_engine("sqlite://").begin() as connection:
        assert legacy_revision(connection,{"users"}) is None
        Base.metadata.create_all(connection)
        names = set(inspect(connection).get_table_names())
        assert legacy_revision(connection,names)=="018_career"
        connection.execute(text("ALTER TABLE tasks ADD COLUMN unknown_flag INTEGER"))
        assert legacy_revision(connection,names) is None


def test_old_migration():
    from alembic import command
    from alembic.config import Config
    with create_engine("sqlite://").begin() as connection:
        cfg = Config("alembic.ini")
        cfg.attributes["connection"] = connection
        for revision in ("009_milestone9_decisions","010_settings_fields","011_user_availability_and_activity","012_task_source","018_career"):
            command.upgrade(cfg, revision)
            assert legacy_revision(connection,set(inspect(connection).get_table_names())) == revision
