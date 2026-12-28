from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.models.job import JobPosting, JobApplication, ApplicationEvent
from datetime import datetime, timezone

class JobRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_postings(self, user_id):
        return (await self.db.scalars(select(JobPosting).where(
            JobPosting.user_id == user_id).order_by(desc(JobPosting.created_at)))).all()

    async def get_posting(self, job_id, user_id):
        return await self.db.scalar(select(JobPosting).where(
            JobPosting.id == job_id, JobPosting.user_id == user_id))

    async def list_applications(self, user_id: UUID) -> List[JobApplication]:
        result = await self.db.execute(
            select(JobApplication)
            .where(JobApplication.user_id == user_id)
            .order_by(desc(JobApplication.updated_at))
        )
        return list(result.scalars().all())

    async def get_application(self, app_id: UUID, user_id: UUID) -> Optional[JobApplication]:
        result = await self.db.execute(
            select(JobApplication)
            .where(JobApplication.id == app_id, JobApplication.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def create_application(self, user_id: UUID, job_id: UUID, status: str = "SAVED", notes: Optional[str] = None) -> JobApplication:
        app = JobApplication(applied_at=datetime.now(timezone.utc) if status == "APPLIED" else None, user_id=user_id, job_id=job_id, status=status, notes=notes)
        self.db.add(app)
        await self.db.flush()
        
        event = ApplicationEvent(
            application_id=app.id,
            event_type="STATUS_CHANGE",
            title=f"Application initialized with status {status}"
        )
        self.db.add(event)
        await self.db.flush()
        await self.db.refresh(app)
        return app

    async def update_status(self, app: JobApplication, new_status: str) -> JobApplication:
        app.status = new_status
        if new_status == "APPLIED" and not app.applied_at:
            app.applied_at = datetime.now(timezone.utc)
            
        event = ApplicationEvent(
            application_id=app.id,
            event_type="STATUS_CHANGE",
            title=f"Moved to {new_status}"
        )
        self.db.add(event)
        await self.db.flush()
        await self.db.refresh(app)
        return app
