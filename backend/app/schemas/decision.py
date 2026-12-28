from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime, date
from pydantic import Field, model_validator
from typing import Optional, List, Dict, Any

class DecisionScoreResponse(BaseModel):
    id: UUID
    option_id: UUID
    criterion_id: UUID
    score: float
    rationale: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class DecisionCriterionResponse(BaseModel):
    id: UUID
    decision_id: UUID
    name: str
    weight: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class DecisionOptionResponse(BaseModel):
    id: UUID
    decision_id: UUID
    name: str
    description: Optional[str] = None
    total_score: float
    created_at: datetime
    scores: List[DecisionScoreResponse] = []

    model_config = ConfigDict(from_attributes=True)

class Outcome(BaseModel):
    chosen_option_id: UUID
    outcome: str = Field(default="", max_length=5000)
    review_date: date | None = None


class DecisionCreate(BaseModel):
    @model_validator(mode="after")
    def validate_comparison(self):
        self.title = self.title.strip()
        self.options = [o.strip() for o in self.options]
        if not 1 <= len(self.title) <= 255 or not 2 <= len(self.options) <= 12:
            raise ValueError("Enter a title and 2 to 12 options.")
        if any(not 1 <= len(o) <= 150 for o in self.options) or len(set(o.casefold() for o in self.options)) != len(self.options):
            raise ValueError("Use different names for each option.")
        names = set()
        for c in self.criteria:
            name = c.get("name")
            weight = c.get("weight")
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100 or name.strip().casefold() in names:
                raise ValueError("Use distinct criterion names.")
            if type(weight) not in (int, float) or not 0 < weight <= 5:
                raise ValueError("Choose a positive weight up to 5.")
            c["name"] = name.strip()
            names.add(c["name"].casefold())
        if not 1 <= len(names) <= 12:
            raise ValueError("Choose 1 to 12 criteria.")
        return self

    title: str
    description: Optional[str] = None
    category: str = "CAREER"
    options: List[str] = []
    criteria: List[Dict[str, Any]] = []

class UpdateOptionScoreRequest(BaseModel):
    option_id: UUID
    criterion_id: UUID
    score: float
    rationale: Optional[str] = None

class DecisionResponse(BaseModel):
    id: UUID
    user_id: UUID
    title: str
    description: Optional[str] = None
    category: str
    status: str
    chosen_option_id: UUID | None = None
    outcome: str | None = None
    review_date: date | None = None
    recommended_option_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    options: List[DecisionOptionResponse] = []
    criteria: List[DecisionCriterionResponse] = []

    model_config = ConfigDict(from_attributes=True)
