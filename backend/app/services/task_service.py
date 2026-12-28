from typing import List, Optional
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.task_repository import TaskRepository
from app.repositories.skill_repository import SkillRepository
from app.models.goal import Goal
from app.services import task_rules
from sqlalchemy import delete
from app.models.skill import TaskSkill
from sqlalchemy import select
from app.repositories.activity_repository import ActivityRepository
from app.schemas.task import TaskCreate, TaskUpdate, TaskResponse

class TaskService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = TaskRepository(db)
        self.skill_repo = SkillRepository(db)
        self.activity_repo = ActivityRepository(db)

    async def list_tasks(
        self,
        user_id: UUID,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        goal_id: Optional[UUID] = None,
        category: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[TaskResponse]:
        tasks = await self.repo.list_by_user(
            user_id=user_id,
            status=status,
            priority=priority,
            goal_id=goal_id,
            category=category,
            limit=limit,
            offset=offset
        )
        return [TaskResponse.model_validate(t) for t in tasks]

    async def get_task(self, task_id: UUID, user_id: UUID) -> TaskResponse:
        task = await self.repo.get_by_id(task_id, user_id)
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
        return TaskResponse.model_validate(task)

    async def validate_goal(self, user_id, goal_id):
        if goal_id and not await self.db.scalar(select(Goal.id).where(
            Goal.user_id == user_id, Goal.id == goal_id
        )):
            raise HTTPException(404, "Goal not found.")

    async def create_task(self, user_id: UUID, data: TaskCreate, *, commit=True) -> TaskResponse:
        data.title = data.title.strip()
        if not data.title:
            raise HTTPException(422, "A task needs a title.")
        await self.validate_goal(user_id, data.goal_id)
        completed = data.status == "COMPLETED"
        if completed:
            data = data.model_copy(update={"status": "TODO"})
        task = await self.repo.create(user_id, data, commit=False)
        if data.parent_id or data.dependencies or data.recurrence or data.milestone:
            await task_rules.validate_links(self.db, task)
        for skill_id in set(data.skill_ids):
            if not await self.skill_repo.get_by_id(skill_id):
                raise HTTPException(404, "Skill not found.")
            self.db.add(TaskSkill(task_id=task.id, skill_id=skill_id))
        await self.activity_repo.create(
            user_id=user_id,
            event_type="TASK_CREATED",
            title=f"Created Task: {task.title}"[:255],
            description=task.description,
            entity_type="task",
            entity_id=task.id,
            payload={
                "priority": task.priority,
                "category": task.category,
                "source": task.source,
                "goal_id": str(task.goal_id) if task.goal_id else None
            }
        )
        if completed:
            return await self.complete_task(task.id, user_id, commit=commit)
        if commit:
            await self.db.commit()
        return TaskResponse.model_validate(task)

    async def update_task(self, task_id: UUID, user_id: UUID, data: TaskUpdate) -> TaskResponse:
        await self.validate_goal(user_id, data.goal_id)
        changes = data.model_dump(exclude_unset=True)
        before = await self.repo.get_by_id(task_id, user_id)
        if not before:
            raise HTTPException(404, "Task not found.")
        if before.status == "COMPLETED" and (changes.get("status", "COMPLETED") != "COMPLETED"
                                             or changes.get("skill_ids") is not None):
            raise HTTPException(409, "Completed work retains its status and skill evidence.")
        complete = changes.get("status") == "COMPLETED"
        if complete:
            changes.pop("status")
        task = await self.repo.update(task_id, user_id, TaskUpdate(**changes), commit=False)
        if not task:
            raise HTTPException(404, "Task not found.")
        await task_rules.validate_links(self.db, task)
        if data.skill_ids is not None:
            await self.db.execute(delete(TaskSkill).where(TaskSkill.task_id == task_id))
            for skill_id in set(data.skill_ids):
                if not await self.skill_repo.get_by_id(skill_id):
                    raise HTTPException(404, "Skill not found.")
                self.db.add(TaskSkill(task_id=task_id, skill_id=skill_id))
            await self.db.flush()
        if complete:
            return await self.complete_task(task_id, user_id)
        if task.status != "COMPLETED":
            task.completed_at = None
        await self.db.commit()
        await self.db.refresh(task)
        return TaskResponse.model_validate(task)

    async def complete_task(
        self,
        task_id: UUID,
        user_id: UUID,
        actual_duration_minutes: Optional[int] = None,
        *, commit: bool = True
    ) -> TaskResponse:
        """
        Completes a task atomically:
        1. Updates task status to COMPLETED and sets completion timestamp.
        2. Sets actual execution duration.
        3. Generates verified evidence for all associated skills.
        4. Recalculates skill scores with diminishing returns.
        5. Logs an immutable ActivityEvent.
        All operations are committed in a single atomic database transaction.
        """
        try:
            rows, links = await task_rules.graph(self.db, user_id)
            task_rules.require_ready(rows, links, task_id)
            changed = await self.repo.mark_completed(task_id, user_id)
            task = await self.repo.get_by_id(task_id, user_id)
            if not task:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")

            if not changed:
                if commit:
                    await self.db.commit()
                await self.db.refresh(task)
                return TaskResponse.model_validate(task)
            if task.recurrence:
                await task_rules.repeat(self.db, task)
            if actual_duration_minutes is not None:
                if actual_duration_minutes < 0:
                    raise HTTPException(422, "Duration must be nonnegative.")
                task.actual_minutes = actual_duration_minutes
                await self.db.flush()

            from app.models.planner import PlannerEntry
            from sqlalchemy import update
            await self.db.execute(update(PlannerEntry).where(
                PlannerEntry.task_id == task_id, PlannerEntry.user_id == user_id,
                PlannerEntry.status == "SCHEDULED"
            ).values(status="COMPLETED"))
            from app.models.learning import LearningPathItem, LearningPath
            item = await self.db.scalar(select(LearningPathItem).join(LearningPath).where(
                LearningPath.user_id == user_id, LearningPathItem.task_id == task_id
            ))
            if item:
                item.status, item.progress = "COMPLETED", 100
                await self.db.flush()
                remaining = await self.db.scalar(select(LearningPathItem.id).where(
                    LearningPathItem.learning_path_id == item.learning_path_id,
                    LearningPathItem.status != "COMPLETED"
                ))
                if not remaining:
                    await self.db.execute(update(LearningPath).where(
                        LearningPath.id == item.learning_path_id
                    ).values(status="COMPLETED"))
            # Wire Evidence Graph for linked skills within the same transaction
            from app.services.skill_service import SkillService
            skill_service = SkillService(self.db)
            await skill_service.on_task_completed(user_id, task.id, task.title, commit=False)

            # Log Activity Event
            await self.activity_repo.create(
                user_id=user_id,
                event_type="TASK_COMPLETED",
                title=f"Completed Task: {task.title}"[:255],
                description=f"Logged {task.actual_minutes} minutes of execution time.",
                entity_type="task",
                entity_id=task.id,
                payload={
                    "actual_minutes": task.actual_minutes,
                    "estimated_minutes": task.estimated_minutes,
                    "goal_id": str(task.goal_id) if task.goal_id else None
                }
            )

            if commit:
                from app.services.daily import save_today
                await save_today(self.db, user_id)
                await self.db.commit()
            else:
                await self.db.flush()
            await self.db.refresh(task)
            return TaskResponse.model_validate(task)

        except Exception:
            await self.db.rollback()
            raise

    async def delete_task(self, task_id: UUID, user_id: UUID) -> dict:
        rows, _ = await task_rules.graph(self.db, user_id)
        if task_id in rows:
            from app.models.planner import PlannerEntry
            await self.db.execute(delete(PlannerEntry).where(PlannerEntry.task_id == task_id))
            await self.db.execute(delete(TaskSkill).where(TaskSkill.task_id == task_id))
            for item in rows.values():
                if item.parent_id == task_id:
                    item.parent_id = None
                if str(task_id) in (item.dependencies or []):
                    item.dependencies = [d for d in item.dependencies if d != str(task_id)]
        success = await self.repo.delete(task_id, user_id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
        return {"message": "Task deleted successfully."}
