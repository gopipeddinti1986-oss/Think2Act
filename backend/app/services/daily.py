"""Daily execution metrics share a profile-local day and UTC storage."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import or_, select
from app.models.focus import FocusSession
from app.models.planner import PlannerEntry
from app.models.productivity import ProductivityMetric
from app.models.task import Task
from app.models.user import UserProfile
from app.repositories.productivity_repository import ProductivityRepository


async def user_zone(db, user_id):
    name = await db.scalar(select(UserProfile.timezone).where(UserProfile.user_id == user_id))
    try:
        return ZoneInfo(name or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return timezone.utc


async def day_bounds(db, user_id):
    zone = await user_zone(db, user_id)
    start = datetime.now(zone).replace(hour=0, minute=0, second=0, microsecond=0)
    return (start.date(), start.astimezone(timezone.utc),
            (start + timedelta(days=1)).astimezone(timezone.utc))


async def today(db, user_id):
    await db.flush()
    day, start, end = await day_bounds(db, user_id)

    def within(column):
        return (column >= start) & (column < end)

    slots = (await db.scalars(select(PlannerEntry).join(Task, Task.id == PlannerEntry.task_id)
                              .order_by(PlannerEntry.start_at).where(
        Task.user_id == user_id, Task.status != "CANCELLED",
        PlannerEntry.user_id == user_id, within(PlannerEntry.start_at),
        PlannerEntry.status != "CANCELLED"
    ))).all()
    done = (Task.status == "COMPLETED") & within(Task.completed_at)
    pending = Task.status.in_(["TODO", "IN_PROGRESS", "SCHEDULED", "PENDING"]) & or_(
        Task.id.in_([s.task_id for s in slots]), within(Task.due_at),
        Task.due_at.is_(None) & within(Task.created_at)
    )
    tasks = (await db.scalars(select(Task).where(
        Task.user_id == user_id, or_(done, pending)
    ).order_by(Task.due_at.asc().nullslast(), Task.created_at.desc()))).all()
    completed = [t for t in tasks if t.status == "COMPLETED"]
    sessions = (await db.scalars(select(FocusSession).where(
        FocusSession.user_id == user_id, FocusSession.status == "COMPLETED",
        within(FocusSession.ended_at)
    ))).all()
    # Manual duration counts only for tasks without timer history.
    timed = set((await db.scalars(select(FocusSession.task_id).where(
        FocusSession.user_id == user_id, FocusSession.status == "COMPLETED",
        FocusSession.task_id.in_([t.id for t in completed])
    ))).all())
    manual = sum(t.actual_minutes for t in completed if t.id not in timed)
    focus = sum(s.productive_seconds for s in sessions) + manual * 60
    distracted = sum(s.distracted_seconds for s in sessions)
    rate = len(completed) / len(tasks) if tasks else 0
    ratio = focus / (focus + distracted) if focus + distracted else 0
    metric = ProductivityMetric(user_id=user_id, date=day, tasks_planned=len(tasks),
                                tasks_completed=len(completed), focus_seconds=focus,
                                distraction_seconds=distracted, score=round(50 * (rate + ratio), 1))
    visible_ids = {t.id for t in tasks}
    return metric, tasks, [s for s in slots if s.task_id in visible_ids]


async def save_today(db, user_id):
    metric, _, _ = await today(db, user_id)
    await ProductivityRepository(db).upsert_daily_snapshot(
        user_id, metric.date, metric.tasks_planned, metric.tasks_completed,
        metric.focus_seconds, metric.distraction_seconds, metric.score
    )
