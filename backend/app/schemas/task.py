from pydantic import Field, BaseModel, ConfigDict, model_validator
from uuid import UUID
from datetime import datetime
from typing import Optional, Any, Literal
from pydantic import field_validator
from datetime import timezone
TaskStatus = Literal["TODO","PENDING","IN_PROGRESS","SCHEDULED","COMPLETED","DEFERRED","CANCELLED"]
PriorityEnum = Literal["LOW","MEDIUM","HIGH","URGENT"]

class Relations(BaseModel):
    parent_id: UUID | None = None
    dependencies: list[UUID] = Field(default_factory=list, max_length=100)
    recurrence: Literal["DAILY", "WEEKLY", "MONTHLY"] | None = None
    milestone: bool = False

    @field_validator("dependencies", mode="before")
    @classmethod
    def old_rows(cls, value):
        return [] if value is None else value

    @field_validator("due_at", check_fields=False)
    @classmethod
    def normalize(cls, value):
        if value:
            return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


class TaskBase(Relations):
    title: str
    description: Optional[str] = None
    goal_id: Optional[UUID] = None
    priority: str = "MEDIUM"  # LOW, MEDIUM, HIGH, URGENT
    status: str = "TODO"      # TODO, IN_PROGRESS, COMPLETED, DEFERRED, CANCELLED
    due_at: Optional[datetime] = None
    estimated_minutes: int = 30
    actual_minutes: int = 0
    category: Optional[str] = None
    source: str = "USER"      # USER, AI, LEARNING, SKILL_GAP, INTERVIEW, SYSTEM

    @model_validator(mode="before")
    def set_duration_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "estimated_duration_minutes" in data and "estimated_minutes" not in data:
                data["estimated_minutes"] = data["estimated_duration_minutes"]
            if "deadline" in data and "due_at" not in data:
                data["due_at"] = data["deadline"]
        return data

class TaskCreate(TaskBase):
    priority: PriorityEnum = "MEDIUM"
    status: TaskStatus = "TODO"
    title: str = Field(min_length=1, max_length=255)
    skill_ids: list[UUID] = Field(default_factory=list, max_length=30)
    estimated_minutes: int = Field(default=30, ge=1, le=1440)
    actual_minutes: int = Field(default=0, ge=0)
    estimated_duration_minutes: Optional[int] = None
    deadline: Optional[datetime] = None

class TaskUpdate(Relations):
    skill_ids: list[UUID] | None = Field(default=None, max_length=30)
    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="after")
    def required_updates(self):
        for key in {"title", "status", "priority", "estimated_minutes", "actual_minutes", "source"} & self.model_fields_set:
            if getattr(self, key) is None:
                raise ValueError(f"{key} is required")
        return self

    title: str | None = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    goal_id: Optional[UUID] = None
    priority: Optional[PriorityEnum] = None
    status: Optional[TaskStatus] = None
    due_at: Optional[datetime] = None
    estimated_minutes: int | None = Field(None, ge=1, le=1440)
    actual_minutes: int | None = Field(None, ge=0)
    category: Optional[str] = None
    source: Optional[str] = None

class TaskCompletePayload(BaseModel):
    actual_duration_minutes: Optional[int] = None
    actual_minutes: int | None = Field(None, ge=0)

class TaskResponse(TaskBase):
    id: UUID
    user_id: UUID
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
