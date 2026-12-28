import re
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.models.interview import InterviewSession, InterviewQuestion

from app.services.catalog import ROLES, PRACTICE
from fastapi import HTTPException


def prompts(role, kind, level, requirements=None):
    title = next((r for r in ROLES if role.lower() in r.lower() or r.lower() in role.lower()),
                 "Backend Software Engineer" if "backend" in role.lower() else "Software Engineer")
    targets = [s["name"] for s in requirements or [] if s["name"] in PRACTICE]
    for index, skill in enumerate(list(dict.fromkeys(targets+list(ROLES[title])))[:2]):
        drill, project, _ = PRACTICE[skill]
        if kind == "BEHAVIORAL":
            question = (f"How did you resolve a disagreement about {skill}?" if index == 0
                        else f"Tell me about a mistake with {skill}. How did you rebuild trust?")
            yield ("Communication", question,
                   "Describe the situation, team goal, my action, feedback, result and lesson learned.")
        elif kind == "SYSTEM_DESIGN":
            yield (skill, f"Design {project}. Where could it fail?",
                   f"Define requirements, data flow, failure recovery, tests and monitoring for {project}.")
        elif level == "EASY":
            yield (skill, f"Which steps would you take to {drill.lower()}?",
                   f"{drill}. Give an example with an expected result.")
        elif skill == "Python":
            yield (skill, "When would you choose asyncio versus worker processes in Python?",
                   "Asyncio uses a non-blocking event loop for network I/O. Delegate CPU-bound tasks to worker processes.")
        else:
            yield (skill, f"{drill}. How would you check the outcome?",
                   f"{drill}. Compare expected and actual results with tests and an edge case.")


def evaluate_interview_answer(question_text, ideal_answer, user_answer):
    def terms(text):
        return set(re.findall(r"[a-z-]{4,}", text.lower())) - {"with", "from", "your", "would", "that"}
    reference = terms(ideal_answer)
    matched = reference & terms(user_answer)
    coverage = min(100, 20 * len(matched))
    detail = min(100, len(set(user_answer.lower().split())) * 4)
    reasoning = 100 if re.search(r"\b(because|while|which|therefore|example|result|instead|when)\b", user_answer, re.I) else 0
    score = round(.6 * coverage + .25 * detail + .15 * reasoning, 1)
    hints = ", ".join(sorted(reference - matched)[:3])
    feedback = f"Consider discussing {hints}." if hints else "Key terms covered. Explain a trade-off."
    if not reasoning:
        feedback += " Add an example and explain why it worked."
    return dict(score=score, rubric_scores=dict(coverage=coverage, detail=detail, reasoning=reasoning),
                ai_feedback=feedback)


class InterviewRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_by_user(self, user_id: UUID) -> List[InterviewSession]:
        result = await self.db.execute(
            select(InterviewSession).where(InterviewSession.user_id == user_id).order_by(desc(InterviewSession.created_at))
        )
        return list(result.scalars().all())

    async def get_by_id(self, session_id: UUID, user_id: UUID) -> Optional[InterviewSession]:
        result = await self.db.execute(
            select(InterviewSession).with_for_update().where(InterviewSession.id == session_id, InterviewSession.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def create_session(self, user_id, role_title, session_type, difficulty, job=None):
        session = InterviewSession(user_id=user_id, role_title=role_title,
                                   session_type=session_type, status="IN_PROGRESS")
        extra = {"EASY": "Give a simple example.", "MEDIUM": "Explain your reasoning.",
                 "HARD": "Compare alternatives under time pressure and quantify the trade-off."}
        session.job_id = job.id if job else None
        for skill, prompt, reference in prompts(role_title, session_type, difficulty,job.required_skills if job else None):
            session.questions.append(InterviewQuestion(
                question_text=f"As a {role_title}: {prompt} {extra[difficulty]}",
                target_skill=skill, difficulty=difficulty, ideal_answer=reference))
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)
        return session

    async def submit_answer(self, session_id: UUID, question_id: UUID, answer: str) -> Optional[InterviewQuestion]:
        result = await self.db.execute(
            select(InterviewQuestion).where(InterviewQuestion.id == question_id, InterviewQuestion.session_id == session_id)
        )
        q = result.scalar_one_or_none()
        if not q:
            return None
        
        if q.user_answer:
            raise HTTPException(409, "Already answered")
        if len(q.session.questions) == 2:
            follow = "What alternative would you compare and how would you measure the result?" if len(answer.split()) >= 20 else "Give a concrete example. What did you do and what changed?"
            q.session.questions.append(InterviewQuestion(target_skill=q.target_skill, difficulty=q.difficulty,
                question_text=f"Follow-up on {q.target_skill}: {follow}",
                ideal_answer="Describe the example, action, alternative, evidence, measured result and lesson."))
        evaluation = evaluate_interview_answer(q.question_text, q.ideal_answer or "", answer)
        q.user_answer = answer
        q.rubric_scores = evaluation["rubric_scores"]
        q.score = evaluation["score"]
        q.ai_feedback = evaluation["ai_feedback"]
        
        await self.db.flush()
        await self.db.refresh(q)
        return q
