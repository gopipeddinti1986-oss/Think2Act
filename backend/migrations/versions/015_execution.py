"""Task relationships, milestones, repeats and decision outcomes."""
from alembic import op
import sqlalchemy as sa

revision = "015_execution"
down_revision = "014_career_accounts"
branch_labels = depends_on = None


def upgrade():
    with op.batch_alter_table("tasks") as b:
        b.add_column(sa.Column("parent_id", sa.Uuid()))
        b.add_column(sa.Column("recurrence", sa.String(12)))
        b.add_column(sa.Column("milestone", sa.Boolean(), nullable=False, server_default=sa.false()))
        b.create_foreign_key("fk_task_parent", "tasks", ["parent_id"], ["id"], ondelete="SET NULL")
    op.add_column("decisions", sa.Column("chosen_option_id", sa.Uuid()))
    op.add_column("decisions", sa.Column("outcome", sa.Text()))
    op.add_column("decisions", sa.Column("review_date", sa.Date()))


def downgrade():
    for column in ["review_date", "outcome", "chosen_option_id"]:
        op.drop_column("decisions", column)
    with op.batch_alter_table("tasks") as b:
        b.drop_constraint("fk_task_parent", type_="foreignkey")
        for column in ["milestone", "recurrence", "parent_id"]:
            b.drop_column(column)
