from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from uuid import UUID
from datetime import datetime
from typing import Optional, List, Dict, Any

class InterviewQuestionResponse(BaseModel):
    id: UUID
    session_id: UUID
    question_text: str
    target_skill: Optional[str] = None
    difficulty: str
    user_answer: Optional[str] = None
    rubric_scores: Dict[str, Any] = {}
    ai_feedback: Optional[str] = None
    ideal_answer: Optional[str] = None
    score: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class InterviewSessionCreate(BaseModel):
    job_id: UUID | None = None
    model_config = ConfigDict(str_strip_whitespace=True)
    role_title: str = Field(default="Backend Software Engineer", min_length=1, max_length=255)
    session_type: Literal["TECHNICAL", "BEHAVIORAL", "SYSTEM_DESIGN"] = "TECHNICAL"
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "MEDIUM"

class SubmitAnswerRequest(BaseModel):
    question_id: UUID
    model_config = ConfigDict(str_strip_whitespace=True)
    answer: str = Field(min_length=1, max_length=8000)

class InterviewSessionResponse(BaseModel):
    id: UUID
    job_id: UUID | None = None
    user_id: UUID
    role_title: str
    session_type: str
    status: str
    overall_score: float
    summary_feedback: Optional[str] = None
    created_at: datetime
    questions: List[InterviewQuestionResponse] = []

    model_config = ConfigDict(from_attributes=True)
