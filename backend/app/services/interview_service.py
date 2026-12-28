from typing import List, Optional
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.interview_repository import InterviewRepository
from app.schemas.evidence import EvidenceCreate
from app.services.skill_service import SkillService
from app.repositories.skill_repository import SkillRepository
from app.repositories.activity_repository import ActivityRepository
from app.schemas.interview import InterviewSessionResponse, InterviewSessionCreate, SubmitAnswerRequest, InterviewQuestionResponse

class InterviewService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.interview_repo = InterviewRepository(db)
        self.skill_repo = SkillRepository(db)
        self.activity_repo = ActivityRepository(db)

    async def list_sessions(self, user_id: UUID) -> List[InterviewSessionResponse]:
        sessions = await self.interview_repo.list_by_user(user_id)
        return [InterviewSessionResponse.model_validate(s) for s in sessions]

    async def start_session(self, user_id: UUID, data: InterviewSessionCreate) -> InterviewSessionResponse:
        job = None
        if data.job_id:
            from app.repositories.job_repository import JobRepository
            job = await JobRepository(self.db).get_posting(data.job_id,user_id)
            if not job:
                raise HTTPException(404,"Job not found")
        role = (job.title+" at "+job.company)[:255] if job else data.role_title
        session = await self.interview_repo.create_session(user_id,role,data.session_type,data.difficulty,job)
        return InterviewSessionResponse.model_validate(session)

    async def get_session(self, user_id: UUID, session_id: UUID) -> InterviewSessionResponse:
        session = await self.interview_repo.get_by_id(session_id, user_id)
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found.")
        return InterviewSessionResponse.model_validate(session)

    async def submit_answer(self, user_id: UUID, session_id: UUID, data: SubmitAnswerRequest) -> InterviewQuestionResponse:
        session = await self.interview_repo.get_by_id(session_id, user_id)
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        
        q = await self.interview_repo.submit_answer(session_id, data.question_id, data.answer)
        if not q:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")

        if all(item.user_answer for item in session.questions):
            weakest = min(session.questions, key=lambda item: item.score)
            session.overall_score = round(sum(item.score for item in session.questions) / len(session.questions), 1)
            session.summary_feedback = f"Review {weakest.target_skill}. {weakest.ai_feedback}"
            session.status = "COMPLETED"

        # Feed back into Evidence & Skill Graph if skill exists
        if q.target_skill and q.score >= 40.0:
            skill = await self.skill_repo.get_by_name(q.target_skill)
            if skill:
                await SkillService(self.db).add_evidence_and_recalculate(
                    user_id, EvidenceCreate(
                        skill_id=skill.id, source_type="INTERVIEW", source_id=q.id,
                        strength=round(q.score / 5.0, 1),
                        description=f"Answered {q.target_skill} question with score {q.score}/100."
                    ), commit=False
                )

        # Emit activity event
        await self.activity_repo.create_event(
            user_id=user_id,
            event_type="INTERVIEW_QUESTION_ANSWERED",
            title=f"Interview question answered for {session.role_title}",
            description=f"Score: {q.score}/100",
            entity_type="INTERVIEW_QUESTION",
            entity_id=q.id,
            payload={"session_id": str(session_id), "score": q.score, "rubric": q.rubric_scores}
        )
        await self.db.commit()

        return InterviewQuestionResponse.model_validate(q)
