"""Explicit user-controlled coach settings."""
from alembic import op
import sqlalchemy as sa

revision = "016_coaching"
down_revision = "015_execution"
branch_labels = depends_on = None


def upgrade():
    op.add_column("user_profiles", sa.Column("coach", sa.JSON()))


def downgrade():
    op.drop_column("user_profiles", "coach")
