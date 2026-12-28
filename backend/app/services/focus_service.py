from typing import List, Optional
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.focus_repository import FocusRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.focus import (
    FocusSessionStart, FocusSessionFinish, FocusSessionResponse, FocusSummaryToday
)

class FocusService:
    def __init__(self, db: AsyncSession):
        self.focus_repo = FocusRepository(db)
        self.task_repo = TaskRepository(db)
        self.db = db

    async def start_session(self, user_id: UUID, data: FocusSessionStart) -> FocusSessionResponse:
        active = await self.focus_repo.get_active_session(user_id)
        if active:
            return FocusSessionResponse.model_validate(active)

        if data.task_id:
            task = await self.task_repo.get_by_id(data.task_id, user_id)
            if not task:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
            if task.status in ("COMPLETED", "CANCELLED"):
                raise HTTPException(409, "Choose an active task.")
            if task.status == "TODO":
                task.status = "IN_PROGRESS"
                await self.db.flush()

        session = await self.focus_repo.create(user_id, data.task_id)
        return FocusSessionResponse.model_validate(session)

    async def get_active_session(self, user_id: UUID) -> Optional[FocusSessionResponse]:
        session = await self.focus_repo.get_active_session(user_id)
        if not session:
            return None
        return FocusSessionResponse.model_validate(session)

    async def finish_session(
        self,
        session_id: UUID,
        user_id: UUID,
        data: FocusSessionFinish
    ) -> FocusSessionResponse:
        if min(data.productive_seconds, data.distracted_seconds) < 0:
            raise HTTPException(422, "Durations must be nonnegative.")
        session = await self.focus_repo.finish(
            session_id=session_id,
            user_id=user_id,
            productive_seconds=data.productive_seconds,
            distracted_seconds=data.distracted_seconds
        )
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Focus session not found.")

        # Update task if completed or update actual duration
        should_complete = data.complete_task or data.mark_task_completed
        if session.task_id:
            task = await self.task_repo.get_by_id(session.task_id, user_id)
            if task:
                task.actual_minutes += int(data.productive_seconds / 60)
                if should_complete:
                    from app.services.task_service import TaskService
                    await TaskService(self.db).complete_task(task.id, user_id, commit=False)

        from app.services.daily import save_today
        from app.repositories.activity_repository import ActivityRepository
        await ActivityRepository(self.db).create(
            user_id, "FOCUS_FINISHED", "Finished a focus session",
            description=f"{data.productive_seconds // 60} min focused, {data.distracted_seconds // 60} min distracted",
            entity_type="focus", entity_id=session.id,
        )
        await save_today(self.db, user_id)
        await self.db.commit()
        await self.db.refresh(session, ["task"])
        return FocusSessionResponse.model_validate(session)

    async def list_sessions(self, user_id: UUID) -> List[FocusSessionResponse]:
        sessions = await self.focus_repo.list_by_user(user_id)
        return [FocusSessionResponse.model_validate(s) for s in sessions]

    async def get_today_summary(self, user_id: UUID) -> FocusSummaryToday:
        count, focus_s, distract_s, ratio = await self.focus_repo.get_today_totals(user_id)
        active = await self.focus_repo.get_active_session(user_id)
        return FocusSummaryToday(
            total_sessions=count,
            total_focus_seconds=focus_s,
            focus_seconds=focus_s,
            total_distraction_seconds=distract_s,
            distracted_seconds=distract_s,
            focus_percentage=ratio,
            focus_ratio=ratio,
            is_active=active is not None,
            active_session=FocusSessionResponse.model_validate(active) if active else None
        )
