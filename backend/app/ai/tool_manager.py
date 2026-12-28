from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.ai.tools.task_tools import CompleteTaskTool, CreateTaskTool
from app.ai.tools.planner_tools import ScheduleTaskTool


class Draft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=2000)
    category: str = Field(default="General", max_length=100)
    priority: Literal["HIGH","LOW","MEDIUM","URGENT"] = "MEDIUM"
    estimated_minutes: int = Field(default=45, ge=1, le=1440)
    skill_id: UUID | None = None
    goal_id: UUID | None = None


class ToolManager:
    def get_tool_definitions(self):
        roadmap = {"name":"create_roadmap", "description":"Propose a learning plan for the current role benchmark.",
                   "parameters":{"type":"object","properties":{}}}
        return [roadmap] + [tool.definition() for tool in (CreateTaskTool, ScheduleTaskTool, CompleteTaskTool)]

    def proposal(self, call, context, breakdown):
        if call.name == "create_task":
            payload = Draft.model_validate(call.arguments).model_dump(mode="json", exclude_none=True)
            skills = {g["skill_id"]:g["skill_name"] for g in context["skill_gaps"]}
            skills.update({s["id"]:s["name"] for s in context["skills"]})
            goals = {g["id"]:g["title"] for g in context["active_goals"]}
            if "skill_id" in payload:
                payload["skill_name"] = skills[payload["skill_id"]]
            if "goal_id" in payload:
                payload["goal_title"] = goals[payload["goal_id"]]
            return dict(action_type="CREATE_TASK", target_type="TASK", payload=payload)
        if breakdown:
            return None
        if call.name == "create_roadmap":
            return dict(action_type="CREATE_ROADMAP", target_type="LEARNING",
                        payload={"role_id": context["role_id"], "title": context["role_benchmark"] + " practice plan"})
        tid = str(UUID(str(call.arguments["task_id"])))
        if call.name == "complete_task":
            task = next(t for t in context["recent_tasks"] if t["id"] == tid)
            return dict(action_type="COMPLETE_TASK", target_type="TASK", target_id=UUID(tid),
                        payload={"task_title": task["title"], "task_id":tid})
        if call.name == "schedule_task":
            # Trust the planner's dates and durations, never an invented slot.
            slot = next(s for s in context["available_blocks"] if s["task_id"] == tid and all(
                datetime.fromisoformat(s[key]) == datetime.fromisoformat(call.arguments[key])
                for key in ("start_at", "end_at")
            ))
            return dict(action_type="SCHEDULE_TASK", target_type="PLANNER", target_id=UUID(tid),
                        payload=slot)
        return None
