from typing import List, Optional
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.learning_repository import LearningRepository
from app.repositories.skill_repository import SkillRepository
from app.schemas.learning import (
    RoleResponse, RoleSkillRequirement, SkillGapItem, SkillGapReport,
    LearningResourceResponse, LearningPathResponse, LearningPathItemResponse,
    GenerateRoadmapRequest, ConvertLearningToTaskResponse
)
from app.schemas.task import TaskCreate, TaskResponse

class LearningService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.learning_repo = LearningRepository(db)
        self.skill_repo = SkillRepository(db)

    async def ensure_defaults(self):
        from app.services.skill_service import SkillService
        await SkillService(self.db).ensure_default_seeds()

    async def list_roles(self) -> List[RoleResponse]:
        await self.ensure_defaults()
        roles = await self.learning_repo.list_roles()
        results: List[RoleResponse] = []
        for r in roles:
            requirements = [
                RoleSkillRequirement(
                    skill_id=rs.skill_id,
                    skill_name=rs.skill.name if rs.skill else "Skill",
                    required_level=float(rs.required_level),
                    importance=rs.importance
                )
                for rs in r.role_skills
            ]
            results.append(RoleResponse(
                id=r.id,
                name=r.name,
                category=r.category,
                description=r.description,
                requirements=requirements
            ))
        return results

    async def compute_skill_gaps(self, user_id: UUID, role_id: Optional[UUID] = None, *, seed=True) -> SkillGapReport:
        if seed:
            await self.ensure_defaults()
        if not role_id:
            roles = await self.learning_repo.list_roles()
            if not roles:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No roles defined.")
            from app.repositories.user_repository import UserRepository
            user = await UserRepository(self.db).get_by_id(user_id)
            target = (user.profile.target_role or "").strip().lower()
            aliases = {"backend developer": "backend software engineer", "frontend engineer": "frontend developer",
                       "ml engineer": "machine learning engineer", "full stack engineer": "full stack developer"}
            role = next((r for r in roles if r.name.lower() == aliases.get(target, target)), roles[0])
        else:
            role = await self.learning_repo.get_role_by_id(role_id)
            if not role:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")

        # User's current skills
        user_skills = await self.skill_repo.list_user_skills(user_id)
        user_skill_map = {us.skill_id: float(us.level) for us in user_skills}

        gaps: List[SkillGapItem] = []
        total_weight = 0.0
        earned_weight = 0.0
        critical_count = 0

        imp_multiplier = {"HIGH": 1.5, "MEDIUM": 1.0, "LOW": 0.5}

        for rs in role.role_skills:
            skill = rs.skill
            current_lvl = user_skill_map.get(rs.skill_id, 0.0)
            req_lvl = float(rs.required_level)
            gap = max(0.0, round(req_lvl - current_lvl, 1))

            weight = imp_multiplier.get(rs.importance, 1.0)
            total_weight += req_lvl * weight
            earned_weight += min(req_lvl, current_lvl) * weight

            # Severity classification
            if gap >= 25.0 and rs.importance == "HIGH":
                severity = "CRITICAL"
                critical_count += 1
                rec_action = f"Prioritize dedicated project practice in {skill.name}"
            elif gap > 15.0:
                severity = "IMPORTANT"
                rec_action = f"Complete structured learning exercises for {skill.name}"
            elif gap > 0.0:
                severity = "MODERATE"
                rec_action = f"Solidify hands-on tasks to close {gap} pt gap"
            else:
                severity = "MINOR"
                rec_action = "Requirement satisfied. Maintain active practice."

            confidence = next((float(s.confidence) for s in user_skills if s.skill_id == rs.skill_id), 0)
            gaps.append(SkillGapItem(
                confidence=confidence, weighted_gap=round(weight * gap, 1),
                skill_id=rs.skill_id,
                skill_name=skill.name if skill else "Skill",
                category=skill.category if skill else "General",
                current_level=current_lvl,
                required_level=req_lvl,
                gap=gap,
                importance=rs.importance,
                severity=severity,
                recommended_action=rec_action
            ))

        # Sort gaps by severity/gap
        severity_order = {"CRITICAL": 4, "IMPORTANT": 3, "MODERATE": 2, "MINOR": 1}
        gaps.sort(key=lambda g: (-g.weighted_gap, -severity_order[g.severity], g.skill_name))

        overall_readiness = round((earned_weight / total_weight * 100), 1) if total_weight > 0 else 0.0

        return SkillGapReport(
            role_id=role.id,
            role_name=role.name,
            overall_readiness=overall_readiness,
            total_gaps=len([g for g in gaps if g.gap > 0]),
            critical_gaps=critical_count,
            gaps=gaps
        )

    async def list_learning_resources(self) -> List[LearningResourceResponse]:
        await self.ensure_defaults()
        res = await self.learning_repo.list_resources()
        return [LearningResourceResponse.model_validate(r) for r in res]

    async def list_user_paths(self, user_id: UUID) -> List[LearningPathResponse]:
        paths = await self.learning_repo.list_paths_by_user(user_id)
        results: List[LearningPathResponse] = []
        for p in paths:
            items_resp = [
                LearningPathItemResponse(
                    id=item.id,
                    learning_path_id=item.learning_path_id, task_id=item.task_id,
                    skill_id=item.skill_id,
                    skill_name=item.skill.name if item.skill else "Skill",
                    title=item.title,
                    sequence_number=item.sequence_number,
                    status=item.status,
                    progress=float(item.progress),
                    resource=LearningResourceResponse.model_validate(item.resource) if item.resource else None
                )
                for item in p.items
            ]
            results.append(LearningPathResponse(
                id=p.id,
                user_id=p.user_id,
                goal_id=p.goal_id,
                role_id=p.role_id,
                title=p.title,
                status=p.status,
                created_at=p.created_at,
                items=items_resp
            ))
        return results

    async def generate_learning_roadmap(
        self,
        user_id: UUID,
        data: GenerateRoadmapRequest, *, commit=True
    ) -> LearningPathResponse:
        gap_report = await self.compute_skill_gaps(user_id, data.role_id, seed=commit)
        
        from app.services.task_service import TaskService
        from app.services.catalog import PRACTICE
        await TaskService(self.db).validate_goal(user_id, data.goal_id)
        if not gap_report.total_gaps:
            raise HTTPException(409, "All requirements for this role are met.")
        path_title = data.title or f"{gap_report.role_name} practice plan"
        path = await self.learning_repo.create_path(
            user_id=user_id,
            title=path_title,
            role_id=gap_report.role_id,
            goal_id=data.goal_id
        )

        resources = await self.learning_repo.list_resources()

        seq = 1
        for gap in gap_report.gaps:
            if gap.gap <= 0:
                continue
            
            # Match a resource if available
            matched_res = None
            for r in resources:
                if any(s.skill_id == gap.skill_id for s in r.skills):
                    matched_res = r
                    break

            drill, project, _ = PRACTICE.get(gap.skill_name, (
                f"Practice the fundamentals of {gap.skill_name}",
                f"a small project demonstrating {gap.skill_name}", None
            ))
            # Skip introductory work when the measured gap is small.
            steps = [f"Build {project}"]
            if gap.gap >= 20 or gap.confidence < 0.4:
                steps.insert(0, drill)
            for index, title in enumerate(steps):
                await self.learning_repo.add_path_item(
                    learning_path_id=path.id, skill_id=gap.skill_id, title=title,
                    sequence_number=seq,
                    resource_id=matched_res.id if matched_res and index == 0 else None
                )
                seq += 1

        if commit:
            await self.db.commit()
        else:
            await self.db.flush()
        full_path = await self.learning_repo.get_path_by_id(path.id, user_id)
        items_resp = [
            LearningPathItemResponse(
                id=item.id,
                learning_path_id=item.learning_path_id, task_id=item.task_id,
                skill_id=item.skill_id,
                skill_name=item.skill.name if item.skill else "Skill",
                title=item.title,
                sequence_number=item.sequence_number,
                status=item.status,
                progress=float(item.progress),
                resource=LearningResourceResponse.model_validate(item.resource) if item.resource else None
            )
            for item in full_path.items
        ]
        return LearningPathResponse(
            id=full_path.id,
            user_id=full_path.user_id,
            goal_id=full_path.goal_id,
            role_id=full_path.role_id,
            title=full_path.title,
            status=full_path.status,
            created_at=full_path.created_at,
            items=items_resp
        )

    async def convert_item_to_task(self, item_id: UUID, user_id: UUID, *, commit=True) -> ConvertLearningToTaskResponse:
        item = await self.learning_repo.get_path_item_by_id(item_id)
        if not item or item.learning_path.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning item not found.")

        from app.services.task_service import TaskService
        from app.repositories.user_repository import UserRepository
        service = TaskService(self.db)
        if item.status == "COMPLETED":
            raise HTTPException(409, "Milestone already completed.")
        if item.task_id:
            return ConvertLearningToTaskResponse(task=await service.get_task(item.task_id, user_id),
                                                 message="Already linked to this task.")
        profile = (await UserRepository(self.db).get_by_id(user_id)).profile
        task = await service.create_task(
            user_id=user_id,
            data=TaskCreate(
                title=item.title,
                description=f"Roadmap milestone for {item.skill.name if item.skill else 'Skill'} from '{item.learning_path.title}'",
                goal_id=item.learning_path.goal_id,
                category="Learning",
                priority="HIGH",
                estimated_minutes=profile.preferred_sprint_minutes,
                source="LEARNING", skill_ids=[item.skill_id]
            ), commit=False
        )
        item.task_id = task.id
        item.status = "IN_PROGRESS"
        item.progress = 0.0
        if commit:
            await self.db.commit()
        else:
            await self.db.flush()

        return ConvertLearningToTaskResponse(
            task=TaskResponse.model_validate(task),
            message="Converted roadmap milestone into active task. Ready for scheduling and focus."
        )

    async def complete_path_item(self, item_id: UUID, user_id: UUID) -> LearningPathItemResponse:
        item = await self.learning_repo.get_path_item_by_id(item_id)
        if not item or item.learning_path.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning item not found.")

        if item.status != "COMPLETED":
            from app.services.task_service import TaskService
            if not item.task_id:
                await self.convert_item_to_task(item_id, user_id, commit=False)
            await TaskService(self.db).complete_task(item.task_id, user_id)

        await self.db.refresh(item, ["skill", "resource"])
        return LearningPathItemResponse(
            id=item.id,
            learning_path_id=item.learning_path_id, task_id=item.task_id,
            skill_id=item.skill_id,
            skill_name=item.skill.name if item.skill else "Skill",
            title=item.title,
            sequence_number=item.sequence_number,
            status=item.status,
            progress=float(item.progress),
            resource=LearningResourceResponse.model_validate(item.resource) if item.resource else None
        )
