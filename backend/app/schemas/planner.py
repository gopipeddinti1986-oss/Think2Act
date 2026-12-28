from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime, timezone
from pydantic import field_validator, AliasChoices, Field
from typing import Optional, List, Any
from app.schemas.task import TaskResponse

class PlannerEntryBase(BaseModel):
    task_id: UUID
    start_at: datetime
    end_at: datetime
    status: str = "SCHEDULED" # SCHEDULED, COMPLETED, MISSED, CANCELLED
    source: str = "MANUAL"    # MANUAL, AUTO_SUGGESTED, AI_COACH

class PlannerEntryCreate(PlannerEntryBase):
    pass

class PlannerEntryUpdate(BaseModel):
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: Optional[str] = None

class PlannerEntryResponse(PlannerEntryBase):
    @field_validator("start_at", "end_at")
    @classmethod
    def restore_timezone(cls, value):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime
    task: Optional[TaskResponse] = None

    model_config = ConfigDict(from_attributes=True)

class AutoScheduleRequest(BaseModel):
    schedule_date: Optional[str] = None

class AutoScheduleSuggestion(BaseModel):
    task_id: UUID
    task_title: str
    start_at: datetime
    end_at: datetime
    priority: str

class AutoScheduleResponse(BaseModel):
    date: str
    available_hours: float
    total_planned_hours: float
    is_overloaded: bool
    suggestions: List[AutoScheduleSuggestion]

class ScheduleSlotProposal(BaseModel):
    task_id: Any
    task_title: str
    priority: str
    estimated_minutes: Optional[int] = 30
    proposed_start_time: Any
    proposed_end_time: Any
    reasoning: Optional[str] = None

class PlannerSuggestionResponse(BaseModel):
    total_suggested_minutes: int
    slots: List[Any]

class ConfirmSlot(BaseModel):
    task_id: UUID
    start_at: datetime = Field(validation_alias=AliasChoices("start_at", "proposed_start_time"))
    end_at: datetime = Field(validation_alias=AliasChoices("end_at", "proposed_end_time"))


class BatchConfirmScheduleRequest(BaseModel):
    confirmed_slots: List[ConfirmSlot] = Field(min_length=1, max_length=200)
