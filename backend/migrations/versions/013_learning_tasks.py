"""Persist a milestone's task so both completion paths share one result."""
from alembic import op
import sqlalchemy as sa

revision = "013_learning_tasks"
down_revision = "012_task_source"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("learning_path_items") as batch:
        batch.add_column(sa.Column("task_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key("fk_milestone_task", "tasks", ["task_id"], ["id"], ondelete="SET NULL")
        batch.create_unique_constraint("uq_milestone_task", ["task_id"])


def downgrade():
    with op.batch_alter_table("learning_path_items") as batch:
        batch.drop_constraint("uq_milestone_task", type_="unique")
        batch.drop_constraint("fk_milestone_task", type_="foreignkey")
        batch.drop_column("task_id")
