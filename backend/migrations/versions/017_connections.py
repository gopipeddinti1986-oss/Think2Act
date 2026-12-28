"""Account links and private scheduling preferences."""
from alembic import op
import sqlalchemy as sa

revision = "017_connections"
down_revision = "016_coaching"
branch_labels = depends_on = None


def upgrade():
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("google_subject", sa.String(255)))
        b.create_unique_constraint("uq_google_subject", ["google_subject"])
        b.add_column(sa.Column("connection_vault", sa.Text()))
    op.add_column("user_profiles", sa.Column("automation", sa.JSON()))


def downgrade():
    op.drop_column("user_profiles", "automation")
    with op.batch_alter_table("users") as b:
        b.drop_constraint("uq_google_subject", type_="unique")
        b.drop_column("google_subject")
        b.drop_column("connection_vault")
