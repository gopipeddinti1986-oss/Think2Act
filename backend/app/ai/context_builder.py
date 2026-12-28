from typing import Dict, Any, List
from uuid import UUID
from datetime import datetime, timedelta
from app.services.daily import today, user_zone
from app.services.planner_service import PlannerService
from app.services.productivity_service import ProductivityService
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.user_repository import UserRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.goal_repository import GoalRepository
from app.repositories.skill_repository import SkillRepository
from app.services.learning_service import LearningService

class ContextBuilder:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)
        self.task_repo = TaskRepository(db)
        self.goal_repo = GoalRepository(db)
        self.skill_repo = SkillRepository(db)
        self.learning_svc = LearningService(db)

    async def build_user_context(self, user_id: UUID) -> Dict[str, Any]:
        user = await self.user_repo.get_by_id(user_id)
        profile = getattr(user, "profile", None)

        total, completed, pending, rate = await self.task_repo.get_summary_counts(user_id)
        tasks = await self.task_repo.list_by_user(user_id, limit=None)
        from app.services.task_rules import actionable
        pending_tasks = [t for t in actionable(tasks) if t.status in ("TODO","IN_PROGRESS")]
        pending_tasks.sort(key=lambda t: {"URGENT":0, "HIGH":1, "MEDIUM":2}.get(t.priority,3))
        goals = await self.goal_repo.list_by_user(user_id)
        active_goals = [g for g in goals if g.status in ("ACTIVE","NOT_STARTED","IN_PROGRESS")]
        user_skills = await self.skill_repo.list_user_skills(user_id)
        metric, _, slots = await today(self.db, user_id)
        total_time = metric.focus_seconds + metric.distraction_seconds
        focus_ratio = round(100 * metric.focus_seconds / total_time) if total_time else 0
        week = await ProductivityService(self.db).get_progress_trends(user_id, 7)
        now = datetime.now(await user_zone(self.db, user_id))
        schedule = []
        for day in (now, now + timedelta(days=1)):
            plan = await PlannerService(self.db).auto_schedule_suggestions(user_id, day)
            for slot in plan.suggestions[:6]:
                schedule.append(slot.model_dump(mode="json"))
        gap_report = await self.learning_svc.compute_skill_gaps(user_id)
        skill_gaps_summary = [g.model_dump(mode="json") for g in gap_report.gaps if g.gap > 0][:6]

        return {
            "now": now.isoformat(),
            "available_blocks": schedule,
            "today": {"planned":metric.tasks_planned, "completed":metric.tasks_completed,
                      "score":metric.score, "distraction_minutes":metric.distraction_seconds//60,
                      "scheduled_blocks":len(slots)},
            "week": {"average":week.average_score, "completed":week.total_completed_tasks,
                     "focus_hours":week.total_focus_hours, "peak":week.peak_focus_time,
                     "estimation_accuracy":week.estimation_accuracy},
            "role_id": str(gap_report.role_id),
            "role_benchmark": gap_report.role_name, "readiness":gap_report.overall_readiness,
            "user": {
                "timezone":str(now.tzinfo),
                "target_role": getattr(profile, "target_role", "Software Engineer") or "Software Engineer",
                "preferred_sprint_minutes": getattr(profile, "preferred_sprint_minutes", 45) or 45,
                "work_start_time": getattr(profile, "work_start_time", "09:00") or "09:00",
                "work_end_time": getattr(profile, "work_end_time", "18:00") or "18:00"
            },
            "tasks_summary": {
                "total": total,
                "completed": completed,
                "pending": len(pending_tasks),
                "rate": rate
            },
            "recent_tasks": [
                {
                    "id": str(t.id),
                    "title": t.title,
                    "due": t.due_at.isoformat() if t.due_at else None,
                    "priority": getattr(t, "priority", "MEDIUM"),
                    "status": str(t.status),
                    "estimated_minutes": getattr(t, "estimated_minutes", 45) or 45
                }
                for t in pending_tasks[:20]
            ],
            "active_goals": [
                {
                    "id": str(g.id),
                    "title": g.title,
                    "priority": getattr(g, "priority", "HIGH"),
                    "progress": getattr(g, "calculated_progress", 0)
                }
                for g in active_goals[:3]
            ],
            "skills": [
                {
                    "id": str(s.skill_id),
                    "name": s.skill.name if s.skill else "Skill",
                    "level": float(s.level)
                }
                for s in user_skills[:6]
            ],
            "skill_gaps": skill_gaps_summary,
            "today_focus_mins": metric.focus_seconds // 60,
            "focus_ratio": focus_ratio
        }