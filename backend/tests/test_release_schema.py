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
