from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.schemas.job import JobPostingResponse, JobApplicationResponse, JobApplicationCreate, JobApplicationUpdateStatus
from app.services.job_service import JobService

from datetime import date
from fastapi import HTTPException, Path
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel, Field
from app.models.job import JobPosting, ApplicationEvent
from app.services.postings import Posting, board, skills

router = APIRouter(prefix="/jobs", tags=["Jobs & Applications"])

@router.get("", response_model=List[JobPostingResponse])
async def list_jobs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = JobService(db)
    return await service.list_matched_jobs(current_user.id)

@router.get("/applications", response_model=List[JobApplicationResponse])
async def list_applications(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = JobService(db)
    return await service.list_applications(current_user.id)

@router.post("/applications", response_model=JobApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    data: JobApplicationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = JobService(db)
    return await service.create_application(current_user.id, data)

@router.patch("/applications/{app_id}/status", response_model=JobApplicationResponse)
async def update_application_status(
    app_id: UUID,
    data: JobApplicationUpdateStatus,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = JobService(db)
    return await service.update_status(current_user.id, app_id, data.status)

@router.get("/board/{token}")
async def preview(token: str = Path(pattern=r"^[a-zA-Z0-9_-]{1,60}$"), user: User = Depends(get_current_user)):
    return await board(token)


@router.post("", response_model=JobPostingResponse, status_code=201)
async def save_job(data: Posting, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    job = JobPosting(**data.model_dump(mode="json", exclude={"required_level"}), user_id=user.id,
                     required_skills=[{"name": name, "required_level": data.required_level}
                                      for name in skills(data.description)])
    db.add(job)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "This link is already saved.")
    return next(p for p in await JobService(db).list_matched_jobs(user.id) if p.id == job.id)


class Reminder(BaseModel):
    notes: str = Field(max_length=4000)
    follow_up_at: date | None


@router.patch("/applications/{app_id}", response_model=JobApplicationResponse)
async def reminder(app_id: UUID, data: Reminder, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    record = await JobService(db).job_repo.get_application(app_id, user.id)
    if not record:
        raise HTTPException(404, "Application not found")
    record.notes, record.follow_up_at = data.notes, data.follow_up_at
    record.events.append(ApplicationEvent(event_type="NOTE", title=f"Follow-up: {data.follow_up_at or 'none'}",
                                          notes=data.notes))
    await db.commit()
    return record
