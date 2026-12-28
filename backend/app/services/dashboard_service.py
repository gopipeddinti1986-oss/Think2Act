from uuid import UUID
from datetime import timezone
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.task_repository import TaskRepository
from app.repositories.goal_repository import GoalRepository
from app.services.learning_service import LearningService
from app.models.user import User
from app.schemas.dashboard import DashboardResponse, TasksSummary, AISuggestion, TodayExecution
from app.schemas.auth import AuthUserResponse
from app.schemas.goal import GoalResponse
from app.schemas.task import TaskResponse

class DashboardService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.task_repo = TaskRepository(db)
        self.goal_repo = GoalRepository(db)

    async def get_dashboard_summary(self, user: User) -> DashboardResponse:
        total, completed, pending, rate = await self.task_repo.get_summary_counts(user.id)
        next_action_model = await self.task_repo.get_next_action(user.id)
        
        from app.services.daily import today
        metric, recent_tasks, slots = await today(self.db, user.id)
        goals = await self.goal_repo.list_by_user(user.id)
        total_focus_mins = metric.focus_seconds // 60
        productivity_score = metric.score

        sprint_mins = getattr(user.profile, "preferred_sprint_minutes", 45) if hasattr(user, "profile") and user.profile and getattr(user.profile, "preferred_sprint_minutes", None) else 45
        if total == 0:
            ai_suggestion = AISuggestion(
                title="Welcome to Think2Act",
                message="Turn your first goal into actionable tasks to start building your execution momentum.",
                action_label="Create Goal",
                action_type="CREATE_GOAL"
            )
        elif pending > 5:
            ai_suggestion = AISuggestion(
                title="Workload Focus",
                message=f"You have {pending} pending tasks. Schedule a focus session for your highest priority task.",
                action_label="Focus Mode",
                action_type="START_FOCUS"
            )
        elif completed > 0 and pending == 0:
            ai_suggestion = AISuggestion(
                title="All Caught Up",
                message="Great execution! All scheduled tasks are complete. Review your progress in analytics.",
                action_label="View Progress",
                action_type="VIEW_PROGRESS"
            )
        else:
            ai_suggestion = AISuggestion(
                title="Execution Momentum",
                message=f"Try a {sprint_mins}-minute focus block for your next task.",
                action_label="Start Focus",
                action_type="START_FOCUS"
            )

        # Real readiness score from LearningService skill gap analysis
        try:
            learning_svc = LearningService(self.db)
            gap_report = await learning_svc.compute_skill_gaps(user.id)
            readiness_score = int(round(gap_report.overall_readiness))
        except Exception:
            readiness_score = 0
            gap_report = None

        today_exec = TodayExecution(
            tasks_completed=metric.tasks_completed,
            focus_minutes=total_focus_mins,
            schedule_count=len(slots)
        )

        seconds = metric.focus_seconds + metric.distraction_seconds
        focused = round(100 * metric.focus_seconds / seconds) if seconds else 0
        titles = {task.id: task.title for task in recent_tasks}
        return DashboardResponse(
            role_name=gap_report.role_name if gap_report else None,
            focus_percent=focused, distraction_percent=100 - focused if seconds else 0,
            schedule=[dict(task_id=s.task_id, title=titles[s.task_id],
                           start_at=(s.start_at if s.start_at.tzinfo else
                                     s.start_at.replace(tzinfo=timezone.utc)).isoformat())
                      for s in slots if s.task_id in titles],
            user=AuthUserResponse.model_validate(user),
            tasks_summary=TasksSummary(
                total=total,
                completed=completed,
                pending=pending,
                completion_rate=rate
            ),
            today_execution=today_exec,
            productivity_score=productivity_score,
            focus_minutes_today=total_focus_mins,
            readiness_score=readiness_score,
            next_action=TaskResponse.model_validate(next_action_model) if next_action_model else None,
            today_tasks=[TaskResponse.model_validate(t) for t in recent_tasks],
            goals=[GoalResponse.model_validate(g) for g in goals[:4]],
            ai_suggestion=ai_suggestion
        )
