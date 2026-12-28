from typing import List, Optional
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.skill_repository import SkillRepository
from app.repositories.evidence_repository import EvidenceRepository
from app.schemas.skill import (
    SkillCreate, SkillResponse, UserSkillResponse, EvidenceItemResponse,
    SkillHistoryPoint
)
from app.schemas.evidence import EvidenceCreate, EvidenceResponse

import asyncio
from app.services.catalog import seed_catalog

_catalog_lock = asyncio.Lock()

DEFAULT_SKILL_SEEDS = [
    {"name": "Python", "category": "Programming", "description": "Core Python programming, OOP, data structures"},
    {"name": "FastAPI", "category": "Backend", "description": "High-performance Python web APIs and dependency injection"},
    {"name": "SQL & PostgreSQL", "category": "Database", "description": "Relational schemas, queries, joins, indexes, transactions"},
    {"name": "Data Structures & Algorithms", "category": "DSA", "description": "Trees, Graphs, Dynamic Programming, Complexity analysis"},
    {"name": "Docker & Containers", "category": "Cloud & DevOps", "description": "Containerization, multi-stage builds, Docker Compose"},
    {"name": "React & TypeScript", "category": "Frontend", "description": "Component architecture, hooks, modern state management"},
    {"name": "Git & Version Control", "category": "DevOps", "description": "Branching, PRs, merge strategies, Git workflows"},
    {"name": "AWS Cloud", "category": "Cloud & DevOps", "description": "Cloud deployment, EC2, S3, IAM, Serverless architecture"},
]

class SkillService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.skill_repo = SkillRepository(db)
        self.evidence_repo = EvidenceRepository(db)

    async def ensure_default_seeds(self):
        async with _catalog_lock:
            await seed_catalog(self.db, DEFAULT_SKILL_SEEDS)

    async def list_skills(self, category: Optional[str] = None) -> List[SkillResponse]:
        await self.ensure_default_seeds()
        skills = await self.skill_repo.list_all(category)
        return [SkillResponse.model_validate(s) for s in skills]

    async def create_skill(self, data: SkillCreate) -> SkillResponse:
        existing = await self.skill_repo.get_by_name(data.name)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Skill already exists.")
        skill = await self.skill_repo.create(data.name, data.category, data.description)
        return SkillResponse.model_validate(skill)

    async def list_user_skills(self, user_id: UUID) -> List[UserSkillResponse]:
        await self.ensure_default_seeds()
        user_skills = await self.skill_repo.list_user_skills(user_id)
        
        known = {us.skill_id for us in user_skills}
        missing = [s for s in await self.skill_repo.list_all() if s.id not in known]
        if missing:
            from app.models.skill import UserSkill
            for skill in missing:
                self.db.add(UserSkill(user_id=user_id, skill_id=skill.id, level=0, confidence=0))
            await self.db.commit()
            user_skills = await self.skill_repo.list_user_skills(user_id)

        responses: List[UserSkillResponse] = []
        for us in user_skills:
            evidence_items = await self.evidence_repo.list_by_user_and_skill(user_id, us.skill_id)
            history_items = await self.skill_repo.get_skill_history(user_id, us.skill_id)
            
            responses.append(UserSkillResponse(
                skill_id=us.skill_id,
                name=us.skill.name if us.skill else "Skill",
                category=us.skill.category if us.skill else "General",
                level=float(us.level),
                confidence=float(us.confidence),
                last_assessed_at=us.last_assessed_at,
                evidence_count=len(evidence_items),
                recent_evidence=[EvidenceItemResponse.model_validate(e) for e in evidence_items[:5]],
                history=[SkillHistoryPoint.model_validate(h) for h in history_items[:10]]
            ))
        return responses

    async def get_user_skill(self, user_id: UUID, skill_id: UUID) -> UserSkillResponse:
        user_skill = await self.skill_repo.get_user_skill(user_id, skill_id)
        if not user_skill:
            skill = await self.skill_repo.get_by_id(skill_id)
            if not skill:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")
            user_skill = await self.skill_repo.update_user_skill_level(user_id, skill_id, 0.0, 0.3)

        evidence_items = await self.evidence_repo.list_by_user_and_skill(user_id, skill_id)
        history_items = await self.skill_repo.get_skill_history(user_id, skill_id)

        return UserSkillResponse(
            skill_id=user_skill.skill_id,
            name=user_skill.skill.name if user_skill.skill else "Skill",
            category=user_skill.skill.category if user_skill.skill else "General",
            level=float(user_skill.level),
            confidence=float(user_skill.confidence),
            last_assessed_at=user_skill.last_assessed_at,
            evidence_count=len(evidence_items),
            recent_evidence=[EvidenceItemResponse.model_validate(e) for e in evidence_items],
            history=[SkillHistoryPoint.model_validate(h) for h in history_items]
        )

    async def add_evidence_and_recalculate(
        self,
        user_id: UUID,
        data: EvidenceCreate,
        commit: bool = True
    ) -> EvidenceResponse:
        import math
        skill = await self.skill_repo.get_by_id(data.skill_id)
        if not skill:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")

        if data.source_id and data.source_type in {"INTERVIEW", "TASK_EXECUTION", "GITHUB", "CODEFORCES", "LEETCODE"}:
            prior = await self.evidence_repo.list_by_user_and_skill(user_id, data.skill_id)
            for entry in prior:
                if entry.source_type == data.source_type and entry.source_id == data.source_id:
                    return EvidenceResponse.model_validate(entry)

        # 1. Record evidence
        evidence = await self.evidence_repo.create(
            user_id=user_id,
            skill_id=data.skill_id,
            source_type=data.source_type,
            description=data.description,
            strength=data.strength,
            source_id=data.source_id,
            commit=False
        )

        # 2. Diminishing-returns evidence scoring engine
        evidence_items = await self.evidence_repo.list_by_user_and_skill(user_id, data.skill_id)
        
        # Group by source_type to apply diminishing returns to repetitive same-source actions
        source_groups: dict = {}
        for e in evidence_items:
            st = e.source_type or "OTHER"
            source_groups.setdefault(st, []).append(float(e.strength))

        total_effective_points = 0.0
        for st, strengths in source_groups.items():
            # Diminishing returns formula: each subsequent evidence item from same source yields 1 / sqrt(i)
            source_pts = sum(s / math.sqrt(idx + 1) for idx, s in enumerate(sorted(strengths, reverse=True)))
            total_effective_points += source_pts

        # Diversity multiplier: reward diverse proof (tasks, projects, interviews, certifications)
        unique_sources = len(source_groups)
        diversity_bonus = 1.0 + (0.12 * max(0, unique_sources - 1))
        weighted_points = total_effective_points * diversity_bonus

        # Asymptotic bounded curve towards 100: prevents infinite gaming with trivial repeats
        # Level reaches ~35 with 3 tasks, ~65 with diverse projects, 85+ with interview & certification proof
        computed_level = min(100.0, round(100.0 * (1.0 - math.exp(-weighted_points / 65.0)), 1))
        
        # Confidence: scales with evidence count and source diversity
        evidence_count = len(evidence_items)
        computed_confidence = min(0.95, round(0.30 + (0.08 * math.sqrt(evidence_count)) + (0.10 * max(0, unique_sources - 1)), 2))

        # 3. Update UserSkill and record history point
        await self.skill_repo.update_user_skill_level(
            user_id=user_id,
            skill_id=data.skill_id,
            level=computed_level,
            confidence=computed_confidence,
            reason=f"Evidence update ({data.source_type}): {data.description[:60]}",
            commit=commit
        )

        return EvidenceResponse.model_validate(evidence)

    async def on_task_completed(self, user_id: UUID, task_id: UUID, task_title: str, commit: bool = True):
        task_skills = await self.skill_repo.get_task_skills(task_id)
        for skill in task_skills:
            await self.add_evidence_and_recalculate(
                user_id=user_id,
                data=EvidenceCreate(
                    skill_id=skill.id,
                    source_type="TASK_EXECUTION",
                    source_id=task_id,
                    strength=12.5,
                    description=f"Successfully completed task: {task_title}"
                ),
                commit=commit
            )
