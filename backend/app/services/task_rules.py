from calendar import monthrange
from datetime import datetime, timedelta, timezone
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import select
from app.models.task import Task
from app.models.skill import TaskSkill
from app.services.daily import user_zone


async def graph(db, user_id):
    rows = (await db.scalars(select(Task).where(Task.user_id == user_id))).all()
    links = {t.id: {UUID(d) for d in t.dependencies or []} for t in rows}
    for t in rows:
        if t.parent_id in links:
            links[t.parent_id].add(t.id)
    return {t.id: t for t in rows}, links


async def validate_links(db, task):
    rows, links = await graph(db, task.user_id)
    if task.milestone and not task.goal_id:
        raise HTTPException(422, "Select a goal for this milestone.")
    if task.recurrence and (not task.due_at or task.parent_id):
        raise HTTPException(422, "Repeats need a due date and cannot be subtasks.")
    if task.parent_id:
        parent = rows.get(task.parent_id)
        if not parent:
            raise HTTPException(404, "Parent task not found.")
        if (parent.status in ("COMPLETED", "CANCELLED") and task.status != "COMPLETED") or parent.recurrence:
            raise HTTPException(409, "Choose an open, non-repeating parent.")
    if task.recurrence and any(t.parent_id == task.id for t in rows.values()):
        raise HTTPException(409, "Move subtasks before enabling repeats.")
    if not links[task.id].issubset(rows):
        raise HTTPException(404, "Prerequisite not found.")
    pending = list(links[task.id])
    seen = set()
    while pending:
        key = pending.pop()
        if key == task.id:
            raise HTTPException(409, "This would create a circular dependency.")
        if key not in seen:
            seen.add(key)
            pending.extend(links.get(key, ()))
    if task.status == "COMPLETED":
        require_ready(rows, links, task.id)


def require_ready(rows, links, key):
    if any(d not in rows or rows[d].status != "COMPLETED" for d in links.get(key, ())):
        raise HTTPException(409, "Finish the subtasks and prerequisites first.")


async def repeat(db, task):
    zone = await user_zone(db, task.user_id)
    due = task.due_at
    due = (due if due.tzinfo else due.replace(tzinfo=timezone.utc)).astimezone(zone)
    if task.recurrence == "MONTHLY":
        month = due.month % 12 + 1
        year = due.year + int(month == 1)
        due = due.replace(year=year, month=month, day=min(due.day, monthrange(year, month)[1]))
    else:
        due += timedelta(days=7 if task.recurrence == "WEEKLY" else 1)
    fields = ("user_id", "goal_id", "title", "description", "priority", "category",
              "estimated_minutes", "recurrence", "source", "dependencies", "milestone")
    successor = Task(**{k: getattr(task, k) for k in fields}, due_at=due.astimezone(timezone.utc))
    db.add(successor)
    await db.flush()
    ids = await db.scalars(select(TaskSkill.skill_id).where(TaskSkill.task_id == task.id))
    db.add_all([TaskSkill(task_id=successor.id, skill_id=k) for k in ids])

def actionable(tasks):
    complete = {str(t.id) for t in tasks if t.status == "COMPLETED"}
    parents = {t.parent_id for t in tasks if t.status != "COMPLETED"}
    return [t for t in tasks if t.id not in parents and set(t.dependencies or []).issubset(complete)]
