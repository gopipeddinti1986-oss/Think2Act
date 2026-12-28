from app.ai.tools.base import BaseTool


class CreateTaskTool(BaseTool):
    name = "create_task"
    description = "Propose creating a new task targeting user career milestones or daily execution."
    parameters = {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Title of the task"},
            "goal_id": {"type":"string", "description":"Optional active goal UUID"},
            "skill_id": {"type":"string", "description":"Optional skill UUID from user data"},
            "description": {"type": "string", "description": "Optional detailed instructions"},
            "priority": {"type": "string", "enum": ["URGENT", "HIGH", "MEDIUM", "LOW"]},
            "estimated_minutes": {"type": "integer", "description": "Estimated duration in minutes"},
            "category": {"type": "string", "description": "Task category e.g. DSA, Learning, System Design"}
        },
        "required": ["title"]
    }


class CompleteTaskTool(BaseTool):
    name = "complete_task"
    description = "Propose completion of an explicitly named open task."
    parameters = {
        "type": "object",
        "properties": {"task_id": {"type": "string"}},
        "required": ["task_id"],
    }
