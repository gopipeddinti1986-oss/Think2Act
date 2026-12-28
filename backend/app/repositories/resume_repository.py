import re
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.models.resume import Resume, ResumeSuggestion

from app.services.postings import skills
from app.services.catalog import ROLES


def sections(text):
    result = {}
    section = "intro"
    for line in text.splitlines():
        heading = line.lower().strip().rstrip(":")
        if heading in {"skills", "technical skills", "summary", "experience", "work experience",
                       "professional experience", "education", "projects", "certifications"}:
            section = heading.split()[-1]
        elif line.strip():
            result.setdefault(section, []).append(line.strip())
    return result


def review(text, role, job):
    parts = sections(text)
    required = [s["name"] for s in job.required_skills] if job else list(ROLES.get(role, skills(role)))
    missing = sorted(set(required) - set(skills(text)))
    advice = []

    def suggest(section, tip, reason):
        advice.append(ResumeSuggestion(section=section, suggestion_type="REVIEW", current_text="",
                                       recommended_text=tip, impact_reason=reason))

    if missing:
        suggest("skills", "If supported by your work, show examples for " + ", ".join(missing),
                "These target skills were not detected.")
    coverage = (len(required) - len(missing)) / len(required) if required else 0
    score = 40 * coverage
    for section in ("skills", "experience", "education"):
        if parts.get(section):
            score += 10
        else:
            suggest(section, f"Include a {section} section if relevant.", "Use a clear heading on its own line.")
    work = " ".join(parts.get("experience", []) + parts.get("projects", []))
    for pattern, tip in [(r"\b(built|led|created|improved|reduced|designed|implemented|tested|automated)\b",
                          "Start a bullet with an action you took."),
                         (r"\d+\s*(%|ms\b|hours\b|users\b|tests\b|seconds\b)",
                          "Include a measured result if you can verify it.")]:
        if re.search(pattern, work, re.I):
            score += 15
        else:
            suggest("experience", tip, "Help the reader understand your contribution.")
    return parts, round(score, 1), advice


class ResumeRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_by_user(self, user_id: UUID) -> List[Resume]:
        result = await self.db.execute(
            select(Resume).where(Resume.user_id == user_id).order_by(desc(Resume.updated_at))
        )
        return list(result.scalars().all())

    async def get_by_id(self, resume_id: UUID, user_id: UUID) -> Optional[Resume]:
        result = await self.db.execute(
            select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def create(self, user_id, title, target_role, raw_text, job):
        parts, score, tips = review(raw_text, target_role, job)
        resume = Resume(user_id=user_id, job_id=job.id if job else None, title=title, target_role=target_role, raw_text=raw_text,
                        parsed_sections=parts, ats_score=score, suggestions=tips)
        self.db.add(resume)
        await self.db.commit()
        await self.db.refresh(resume)
        return resume

    async def apply_suggestion(self, resume_id, suggestion_id, user_id):
        resume = await self.get_by_id(resume_id, user_id)
        if resume:
            for tip in resume.suggestions:
                if tip.id == suggestion_id:
                    tip.is_applied = True
                    await self.db.commit()
                    return resume
