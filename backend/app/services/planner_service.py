from app.services.task_rules import actionable
from app.services.connections import busy_slots
from typing import List, Optional, Any
from uuid import UUID
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.planner_repository import PlannerRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository
from app.schemas.planner import (
    PlannerEntryCreate, PlannerEntryUpdate, PlannerEntryResponse,
    AutoScheduleResponse, AutoScheduleSuggestion
)

def utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


class PlannerService:
    def __init__(self, db: AsyncSession):
        self.planner_repo = PlannerRepository(db)
        self.task_repo = TaskRepository(db)
        self.user_repo = UserRepository(db)

    async def list_entries(
        self,
        user_id: UUID,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> List[PlannerEntryResponse]:
        entries = await self.planner_repo.list_by_user_and_range(user_id, start_time, end_time)
        return [PlannerEntryResponse.model_validate(e) for e in entries]

    async def create_entry(self, user_id: UUID, data: PlannerEntryCreate, *, commit: bool = True) -> PlannerEntryResponse:
        # Verify task belongs to user
        task = await self.task_repo.get_by_id(data.task_id, user_id)
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
        
        data.start_at, data.end_at = utc(data.start_at), utc(data.end_at)
        if data.end_at <= data.start_at:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="End time must be after start time.")

        if task.status in ("CANCELLED", "COMPLETED"):
            raise HTTPException(409, "This task is no longer active.")
        if busy_slots(await self.user_repo.get_by_id(user_id),data.start_at,data.end_at):
            raise HTTPException(409, "This overlaps a connected calendar.")
        if await self.planner_repo.overlaps(user_id, data.start_at, data.end_at):
            raise HTTPException(409, "The proposed block overlaps another block.")
        entry = await self.planner_repo.create(user_id, data, commit=commit)
        return PlannerEntryResponse.model_validate(entry)

    async def update_entry(self, entry_id: UUID, user_id: UUID, data: PlannerEntryUpdate) -> PlannerEntryResponse:
        existing = await self.planner_repo.get_by_id(entry_id, user_id)
        if not existing:
            raise HTTPException(404, "Planner entry not found.")
        if existing.status in ("COMPLETED", "CANCELLED") or existing.task.status in ("COMPLETED", "CANCELLED"):
            raise HTTPException(409, "Only active or missed blocks can be moved.")
        start = utc(data.start_at or existing.start_at)
        end = utc(data.end_at or existing.end_at)
        if end <= start:
            raise HTTPException(400, "End time must be after start time.")
        if busy_slots(await self.user_repo.get_by_id(user_id),start,end):
            raise HTTPException(409, "This overlaps a connected calendar.")
        if any(e.id != entry_id for e in await self.planner_repo.overlaps(user_id, start, end)):
            raise HTTPException(409, "The proposed block overlaps another block.")
        data.start_at, data.end_at = start, end
        entry = await self.planner_repo.update(entry_id, user_id, data)
        if not entry:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Planner entry not found.")
        return PlannerEntryResponse.model_validate(entry)

    async def delete_entry(self, entry_id: UUID, user_id: UUID) -> dict:
        success = await self.planner_repo.delete(entry_id, user_id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Planner entry not found.")
        return {"message": "Planner entry deleted successfully."}

    async def auto_schedule_suggestions(self, user_id: UUID, schedule_date: datetime) -> AutoScheduleResponse:
        # Fetch user profile for work hours and preferred sprint duration
        user = await self.user_repo.get_by_id(user_id)
        work_start_str = (user.profile.work_start_time if user and user.profile and user.profile.work_start_time else "09:00")
        work_end_str = (user.profile.work_end_time if user and user.profile and user.profile.work_end_time else "18:00")
        preferred_sprint = (user.profile.preferred_sprint_minutes if user and user.profile and user.profile.preferred_sprint_minutes else 45)

        start_h, start_m = [int(p) for p in work_start_str.split(":")[:2]]
        end_h, end_m = [int(p) for p in work_end_str.split(":")[:2]]

        from app.services.daily import user_zone
        zone = await user_zone(self.planner_repo.db, user_id)
        schedule_date = schedule_date.replace(tzinfo=zone)
        day_start = schedule_date.replace(hour=start_h, minute=start_m, second=0, microsecond=0)
        day_end = schedule_date.replace(hour=end_h, minute=end_m, second=0, microsecond=0)

        # Query existing planner entries on this day
        day_range_start = schedule_date.replace(hour=0, minute=0, second=0, microsecond=0)
        day_range_end = schedule_date.replace(hour=23, minute=59, second=59, microsecond=999999)
        day_start, day_end = utc(day_start), utc(day_end)
        now = datetime.now(timezone.utc)
        day_start = max(day_start, (now + timedelta(seconds=59)).replace(second=0, microsecond=0))
        existing_entries = await self.planner_repo.overlaps(
            user_id, utc(day_range_start), utc(day_range_end)
        )

        occupied_slots: List[tuple] = busy_slots(user, day_start, day_end)
        already_scheduled_task_ids = set()
        for e in existing_entries:
            if getattr(e, "status", None) != "CANCELLED":
                occupied_slots.append((utc(e.start_at), utc(e.end_at)))
                if getattr(e, "task_id", None):
                    already_scheduled_task_ids.add(e.task_id)

        occupied_slots.sort(key=lambda x: x[0])

        # Count the union of occupied time, including blocks crossing midnight.
        cursor = day_start
        free = 0
        for start, end in occupied_slots:
            if start >= day_end:
                break
            free += max(0, (start - cursor).total_seconds())
            cursor = max(cursor, end)
        available_hours = round((free + max(0, (day_end - cursor).total_seconds())) / 3600, 1)

        # Get pending tasks
        pending_tasks = await self.task_repo.list_by_user(user_id, limit=None)
        unscheduled_tasks = [
            t for t in actionable(pending_tasks)
            if t.id not in already_scheduled_task_ids and t.status in ("TODO", "IN_PROGRESS")
        ]

        priority_weight = {"URGENT": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
        sorted_tasks = sorted(unscheduled_tasks, key=lambda t: (
            not (t.due_at and utc(t.due_at) <= day_end), -priority_weight.get(t.priority, 1),
            utc(t.due_at) if t.due_at else datetime.max.replace(tzinfo=timezone.utc)))
        from app.services.coaching import preferences
        budget = (await preferences(self.planner_repo.db, user_id)).daily_minutes
        budget -= sum((end - start).total_seconds() / 60 for start, end in occupied_slots)

        suggestions: List[AutoScheduleSuggestion] = []
        total_planned_minutes = 0
        current_slot = day_start

        for task in sorted_tasks:
            duration = task.estimated_minutes or preferred_sprint
            if total_planned_minutes + duration > budget:
                continue
            dur_delta = timedelta(minutes=duration)

            candidate = current_slot
            for start, end in occupied_slots:
                if candidate + dur_delta <= start:
                    break
                if candidate < end:
                    candidate = end + timedelta(minutes=10)
            slot_end = candidate + dur_delta
            if slot_end > day_end:
                continue  # A shorter later task may still fit.
            current_slot = candidate

            suggestions.append(AutoScheduleSuggestion(
                task_id=task.id,
                task_title=task.title,
                start_at=current_slot,
                end_at=slot_end,
                priority=task.priority
            ))
            total_planned_minutes += duration
            occupied_slots.append((current_slot, slot_end))
            occupied_slots.sort(key=lambda x: x[0])
            current_slot = slot_end + timedelta(minutes=15)

        total_planned_hours = round(total_planned_minutes / 60.0, 1)
        is_overloaded = (len(suggestions) < len(sorted_tasks)) or (total_planned_hours > available_hours)

        return AutoScheduleResponse(
            date=schedule_date.strftime("%Y-%m-%d"),
            available_hours=available_hours,
            total_planned_hours=total_planned_hours,
            is_overloaded=is_overloaded,
            suggestions=suggestions
        )

    async def generate_schedule_suggestions(
        self,
        user_id: Any,
        work_start: datetime,
        work_end: datetime
    ) -> dict:
        uid = UUID(str(user_id)) if not isinstance(user_id, UUID) else user_id
        work_start, work_end = utc(work_start), utc(work_end)
        pending_tasks = await self.task_repo.list_by_user(uid, limit=None)
        active_tasks = [t for t in actionable(pending_tasks) if str(t.status) not in ("COMPLETED", "CANCELLED")]

        existing_entries = await self.planner_repo.list_by_user_and_range(uid, work_start, work_end)
        occupied_slots = [(utc(e.start_at), utc(e.end_at)) for e in existing_entries if getattr(e, "status", None) != "CANCELLED"]
        occupied_slots.extend(busy_slots(await self.user_repo.get_by_id(uid),work_start,work_end))
        occupied_slots.sort(key=lambda x: x[0])
        already_scheduled_task_ids = {e.task_id for e in existing_entries if getattr(e, "task_id", None)}

        unscheduled_tasks = [t for t in active_tasks if t.id not in already_scheduled_task_ids]

        priority_weight = {"URGENT": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
        sorted_tasks = sorted(
            unscheduled_tasks,
            key=lambda t: (
                priority_weight.get(str(getattr(t, "priority", "MEDIUM")), 2),
                -(t.due_at.timestamp() if getattr(t, "due_at", None) else 0)
            ),
            reverse=True
        )

        slots = []
        current_pointer = work_start
        for task in sorted_tasks:
            duration_mins = getattr(task, "estimated_minutes", None) or getattr(task, "estimated_duration_minutes", None) or 45
            dur = timedelta(minutes=duration_mins)

            conflict = True
            while conflict:
                conflict = False
                for occ_s, occ_e in occupied_slots:
                    s_cmp = occ_s.replace(tzinfo=current_pointer.tzinfo) if (occ_s.tzinfo and not current_pointer.tzinfo) or (not occ_s.tzinfo and current_pointer.tzinfo) else occ_s
                    e_cmp = occ_e.replace(tzinfo=current_pointer.tzinfo) if (occ_e.tzinfo and not current_pointer.tzinfo) or (not occ_e.tzinfo and current_pointer.tzinfo) else occ_e
                    if max(current_pointer, s_cmp) < min(current_pointer + dur, e_cmp):
                        current_pointer = e_cmp + timedelta(minutes=10)
                        conflict = True
                        break

            if current_pointer + dur > work_end:
                break
            slots.append({
                "task_id": str(task.id),
                "task_title": task.title,
                "priority": str(getattr(task, "priority", "MEDIUM")),
                "estimated_minutes": duration_mins,
                "proposed_start_time": current_pointer.isoformat(),
                "proposed_end_time": (current_pointer + dur).isoformat(),
                "reasoning": f"Prioritized for optimal execution block ({task.priority})"
            })
            occupied_slots.append((current_pointer, current_pointer + dur))
            occupied_slots.sort(key=lambda x: x[0])
            current_pointer += dur + timedelta(minutes=10)

        total_suggested_minutes = sum(s["estimated_minutes"] for s in slots)
        return {
            "total_suggested_minutes": total_suggested_minutes,
            "slots": slots
        }

    async def confirm_schedule_suggestions(
        self,
        user_id: Any,
        confirmed_slots: List[Any]
    ) -> dict:
        uid = UUID(str(user_id)) if not isinstance(user_id, UUID) else user_id
        scheduled_entries = []
        for slot in confirmed_slots:
            entry = await self.create_entry(uid, PlannerEntryCreate(
                task_id=slot.task_id, start_at=slot.start_at, end_at=slot.end_at,
                source="AUTO_SUGGESTED"
            ), commit=False)
            scheduled_entries.append(str(entry.id))
        await self.planner_repo.db.commit()
        return {"confirmed": len(scheduled_entries), "entry_ids": scheduled_entries}
