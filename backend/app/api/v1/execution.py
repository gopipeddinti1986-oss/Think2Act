from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.goal import Goal
from app.models.planner import PlannerEntry
from app.models.task import Task
from app.models.user import User
from app.repositories.activity_repository import ActivityRepository
from app.schemas.evidence import EvidenceCreate
from app.schemas.task import TaskCreate
from app.services.skill_service import SkillService
from app.services.task_service import TaskService

router = APIRouter()


class Setup(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    user_mode: Literal["student", "employee"]
    target_role: str = Field(min_length=1, max_length=100)
    goal: str = Field(min_length=1, max_length=200)
    timezone: str
    work_start_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    work_end_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    preferred_sprint_minutes: int = Field(ge=5, le=180)
    skill_ids: list[UUID] = Field(default_factory=list, max_length=30)
    reminders: bool = True


@router.post("/onboarding")
async def onboard(data: Setup, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if data.work_start_time >= data.work_end_time:
        raise HTTPException(422, "Choose a work window ending after it starts.")
    try:
        ZoneInfo(data.timezone)
    except (ValueError, ZoneInfoNotFoundError):
        raise HTTPException(422, "Choose a valid time zone.")
    profile = user.profile
    for key in ("user_mode", "target_role", "timezone", "work_start_time", "work_end_time",
                "preferred_sprint_minutes"):
        setattr(profile, key, getattr(data, key))
    profile.career_goal = data.goal
    profile.notification_preferences = {**(profile.notification_preferences or {}),
                                        "execution_reminders": data.reminders}
    goal = await db.scalar(select(Goal).where(Goal.user_id == user.id, Goal.title == data.goal))
    if not goal:
        goal = Goal(user_id=user.id, title=data.goal)
        db.add(goal)
        await db.flush()
    skills = SkillService(db)
    for sid in set(data.skill_ids):
        if not await skills.evidence_repo.list_by_user_and_skill(user.id, sid):
            await skills.add_evidence_and_recalculate(user.id, EvidenceCreate(
                skill_id=sid, source_type="MANUAL", strength=5,
                description="Self-reported during onboarding"
            ), commit=False)
    await ActivityRepository(db).create(user.id, "PROFILE_SETUP", "Set up a goal and daily routine",
                                        description=data.goal, entity_id=goal.id, entity_type="goal")
    await db.commit()
    return {"goal_id": goal.id}


class Thought(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=4000)
    tasks: list[TaskCreate] = Field(min_length=1, max_length=30)


@router.post("/thoughts", status_code=201)
async def approve(data: Thought, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    service = TaskService(db)
    titles = set()
    created = []
    for task in data.tasks:
        title = task.title.strip().casefold()
        if title in titles:
            raise HTTPException(422, "Remove duplicate titles before approving.")
        titles.add(title)
        task.source, task.status, task.actual_minutes = "THOUGHT", "TODO", 0
        created.append(await service.create_task(user.id, task, commit=False))
    await ActivityRepository(db).create(
        user.id, "THOUGHT_APPROVED", f"Turned a thought into {len(created)} task(s)",
        description=data.text, payload={"tasks": [str(t.id) for t in created]}
    )
    await db.commit()
    return created


@router.get("/reminders")
async def reminders(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not (user.profile.notification_preferences or {}).get("execution_reminders", True):
        return []
    now = datetime.now(timezone.utc)
    horizon = now + timedelta(minutes=15)
    active = (Task.user_id == user.id, Task.status.in_(["TODO", "IN_PROGRESS", "SCHEDULED"]))
    due = await db.scalars(select(Task).where(*active, Task.due_at <= horizon))
    blocks = await db.execute(select(PlannerEntry, Task).join(Task, Task.id == PlannerEntry.task_id)
        .where(*active, PlannerEntry.user_id == user.id, PlannerEntry.status == "SCHEDULED",
               PlannerEntry.start_at <= horizon, PlannerEntry.end_at >= now - timedelta(days=1)))

    def utc(value):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)

    items = [dict(task_id=t.id, title=t.title, at=utc(t.due_at),
                  kind="Overdue" if utc(t.due_at) < now else "Due soon") for t in due]
    for block, task in blocks:
        start, end = utc(block.start_at), utc(block.end_at)
        kind = "Missed block" if end <= now else "Start now" if start <= now else "Starting soon"
        items.append(dict(task_id=task.id, title=task.title, at=start, kind=kind))
    return sorted(items, key=lambda item: abs((item["at"] - now).total_seconds()))
