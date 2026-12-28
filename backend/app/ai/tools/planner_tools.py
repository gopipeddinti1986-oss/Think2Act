from app.ai.tools.base import BaseTool


class ScheduleTaskTool(BaseTool):
    name = "schedule_task"
    description = "Propose scheduling an existing task into a specific time slot on the user's planner."
    parameters = {
        "type": "object",
        "properties": {
            "task_id": {"type": "string", "description": "UUID of the task to schedule"},
            "start_at": {"type": "string", "description": "ISO format start datetime"},
            "end_at": {"type": "string", "description": "ISO format end datetime"},
            "reason": {"type": "string", "description": "Reasoning for the scheduled window"}
        },
        "required": ["task_id", "start_at", "end_at"]
    }
