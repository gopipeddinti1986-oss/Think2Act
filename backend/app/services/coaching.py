from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from app.models.user import UserProfile


class Preferences(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    memory: str = Field(default="", max_length=800)
    permission: Literal["advice", "drafts", "proposals"] = "proposals"
    local_only: bool = False
    daily_minutes: int = Field(default=480, ge=15, le=1440)


async def preferences(db, user_id):
    raw = await db.scalar(select(UserProfile.coach).where(UserProfile.user_id == user_id))
    return Preferences.model_validate(raw or {})


def permitted(name, permission):
    return permission == "proposals" or (permission == "drafts" and name in ("CREATE_TASK", "create_task"))


def insights(context):
    week, today = context["week"], context["today"]
    open_tasks = context["recent_tasks"]
    gaps = context["skill_gaps"]
    suggestions = []
    if today["distraction_minutes"] >= 15:
        suggestions.append("Try a shorter focus block and turn off interruptions for one sprint.")
    if week["focus_hours"] and week["peak"]:
        suggestions.append(f"Your recent peak focus window is {week['peak']}. Reserve it for demanding work.")
    if open_tasks:
        task = open_tasks[0]
        suggestions.append(f"Start with {task['title']} ({task['priority'].lower()} priority).")
    if gaps:
        suggestions.append(f"Practice {gaps[0]['skill_name']} toward {context['role_benchmark']}.")
    return {"week": week, "today": today, "recommendations": suggestions,
            "next_blocks": context["available_blocks"][:4], "readiness": context["readiness"]}
