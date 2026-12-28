from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, or_, and_
from sqlalchemy.orm import selectinload
from app.api.deps import get_current_user, get_db
from app.models.task import Task
from app.models.goal import Goal
from app.models.planner import PlannerEntry
from app.models.decision import Decision
from app.models.job import JobPosting
from app.models.learning import LearningPath
from app.models.interview import InterviewSession
from app.models.resume import Resume
from app.models.activity import ActivityEvent
from app.schemas.planner import PlannerEntryResponse

router = APIRouter()


@router.get("/search")
async def search(q: str = Query(min_length=1, max_length=100), user=Depends(get_current_user), db=Depends(get_db)):
    term = q.strip()
    if not term:
        return []
    sources = [
        ("tasks", Task, Task.title, Task.description),
        ("goals", Goal, Goal.title, Goal.description),
        ("decisions", Decision, Decision.title, Decision.description),
        ("jobs", JobPosting, JobPosting.title, JobPosting.company),
        ("learning", LearningPath, LearningPath.title, LearningPath.status),
        ("resume", Resume, Resume.title, Resume.target_role),
        ("interviews", InterviewSession, InterviewSession.role_title, InterviewSession.session_type),
        ("history", ActivityEvent, ActivityEvent.title, ActivityEvent.description),
    ]
    matches = []
    for page, model, title, detail in sources:
        rows = await db.execute(select(model.id, title, detail).where(
            model.user_id == user.id, or_(title.icontains(term, autoescape=True),
                                        detail.icontains(term, autoescape=True))
        ).order_by(model.created_at.desc()).limit(8))
        matches.extend(dict(page=page, id=key, title=name, detail=(description or "")[:100])
                       for key, name, description in rows)
    return matches


@router.get("/missed-blocks", response_model=list[PlannerEntryResponse])
async def missed(user=Depends(get_current_user), db=Depends(get_db)):
    return (await db.scalars(select(PlannerEntry).join(Task).options(selectinload(PlannerEntry.task)).where(
        PlannerEntry.user_id == user.id, Task.user_id == user.id,
        Task.status.not_in(["COMPLETED", "CANCELLED"]),
        or_(PlannerEntry.status == "MISSED", and_(PlannerEntry.status == "SCHEDULED",
                                                  PlannerEntry.end_at < datetime.now(timezone.utc)))
    ).order_by(PlannerEntry.end_at.desc()).limit(50))).all()

from uuid import UUID
from fastapi import HTTPException


@router.get("/history-item/{key}")
async def activity(key: UUID, user=Depends(get_current_user), db=Depends(get_db)):
    record = await db.scalar(select(ActivityEvent).where(ActivityEvent.user_id == user.id, ActivityEvent.id == key))
    if not record:
        raise HTTPException(404, "Activity not found")
    return dict(id=key, title=record.title, description=record.description, occurred_at=record.occurred_at)

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from app.repositories.activity_repository import ActivityRepository


class Feedback(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    topic: Literal["Usability","Accessibility","Bug","Suggestion"]
    message: str = Field(min_length=1,max_length=2000)


@router.post("/beta/feedback",status_code=201)
async def feedback(data: Feedback,user=Depends(get_current_user),db=Depends(get_db)):
    await ActivityRepository(db).create(user.id,"BETA_FEEDBACK",f"Beta feedback / {data.topic}",
                                        description=data.message)
    await db.commit()
    return {"saved":True}
