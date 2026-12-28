"""Save career filters and application preparation context."""
import sqlalchemy as sa
from alembic import op

revision = "018_career"
down_revision = "017_connections"
branch_labels = depends_on = None


def upgrade():
    op.add_column("user_profiles", sa.Column("job_preferences", sa.JSON()))
    op.add_column("resumes", sa.Column("job_id", sa.Uuid()))
    op.add_column("interview_sessions", sa.Column("job_id", sa.Uuid()))


def downgrade():
    for table in ("interview_sessions", "resumes"):
        op.drop_column(table, "job_id")
    op.drop_column("user_profiles", "job_preferences")
