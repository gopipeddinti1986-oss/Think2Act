"""Private postings, application dates and account recovery."""
from alembic import op
import sqlalchemy as sa

revision = "014_career_accounts"
down_revision = "013_learning_tasks"
branch_labels = depends_on = None


def upgrade():
    op.add_column("users", sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("reset_digest", sa.String(64)))
    op.add_column("users", sa.Column("reset_until", sa.DateTime(timezone=True)))
    op.add_column("job_applications", sa.Column("follow_up_at", sa.Date()))
    with op.batch_alter_table("job_postings") as batch:
        batch.add_column(sa.Column("user_id", sa.Uuid()))
        batch.add_column(sa.Column("source_url", sa.String(1024)))
        batch.create_foreign_key("fk_job_owner", "users", ["user_id"], ["id"], ondelete="CASCADE")
        batch.create_index("ix_job_owner_url", ["user_id", "source_url"], unique=True)


def downgrade():
    with op.batch_alter_table("job_postings") as batch:
        batch.drop_index("ix_job_owner_url")
        batch.drop_constraint("fk_job_owner", type_="foreignkey")
        batch.drop_column("source_url")
        batch.drop_column("user_id")
    op.drop_column("job_applications", "follow_up_at")
    for field in ("reset_until", "reset_digest", "session_version"):
        op.drop_column("users", field)
