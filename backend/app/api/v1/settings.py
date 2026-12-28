from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User, UserProfile
from app.models.goal import Goal
from app.models.task import Task
from app.models.skill import UserSkill, Skill, Evidence
from app.models.decision import Decision

router = APIRouter()

@router.get("", response_model=Dict[str, Any])
async def get_settings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = profile_result.scalars().first()

    return {
        "user_id": str(current_user.id),
        "name": current_user.name,
        "email": current_user.email,
        "user_mode": profile.user_mode if profile else "student",
        "timezone": profile.timezone if profile else "UTC",
        "bio": profile.bio if profile else "",
        "location": profile.location if profile else "",
        "organization": profile.organization if profile else "",
        "education": profile.education if profile else "",
        "experience": profile.experience if profile else "",
        "career_goal": profile.career_goal if profile else "",
        "target_role": getattr(profile, "target_role", None) or "",
        "target_companies": getattr(profile, "target_companies", None) or [],
        "career_mode": getattr(profile, "career_mode", None) or "ACTIVE_SEARCH",
        "experience_level": getattr(profile, "experience_level", None) or "Entry",
        "github_handle": getattr(profile, "github_handle", None) or "",
        "linkedin_profile_url": getattr(profile, "linkedin_profile_url", None) or "",
        "leetcode_username": getattr(profile, "leetcode_username", None) or "",
        "work_start_time": getattr(profile, "work_start_time", "09:00") or "09:00",
        "work_end_time": getattr(profile, "work_end_time", "18:00") or "18:00",
        "preferred_sprint_minutes": getattr(profile, "preferred_sprint_minutes", 45) or 45,
        "notification_preferences": getattr(profile, "notification_preferences", {}) or {},
    }

@router.put("/profile")
async def update_profile(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    if "name" in payload and payload["name"]:
        current_user.name = payload["name"]

    profile_result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = profile_result.scalars().first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    for field in [
        "bio", "location", "organization", "education", "experience",
        "user_mode", "timezone", "career_goal", "experience_level"
    ]:
        if field in payload and payload[field] is not None:
            setattr(profile, field, payload[field])

    await db.commit()
    return {"message": "Profile updated successfully."}

@router.put("/career")
async def update_career_settings(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = profile_result.scalars().first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    if "target_role" in payload:
        profile.target_role = payload["target_role"]
    if "target_companies" in payload:
        profile.target_companies = payload["target_companies"]
    if "career_mode" in payload:
        profile.career_mode = payload["career_mode"]
    if "experience_level" in payload:
        profile.experience_level = payload["experience_level"]
    if "experience" in payload:
        profile.experience = payload["experience"]

    await db.commit()
    return {"message": "Career preferences updated successfully."}

@router.put("/availability")
async def update_availability(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = profile_result.scalars().first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    import re
    start = str(payload.get("work_start_time", profile.work_start_time))
    end = str(payload.get("work_end_time", profile.work_end_time))
    sprint = payload.get("preferred_sprint_minutes", profile.preferred_sprint_minutes)
    if (not all(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", t) for t in (start, end))
            or start >= end or not isinstance(sprint, int) or not 5 <= sprint <= 180):
        raise HTTPException(422, "Check work hours and sprint duration.")
    profile.work_start_time, profile.work_end_time = start, end
    profile.preferred_sprint_minutes = sprint
    if "execution_reminders" in payload:
        profile.notification_preferences = {**(profile.notification_preferences or {}),
                                            "execution_reminders": bool(payload["execution_reminders"])}

    await db.commit()
    return {"message": "Work availability updated successfully."}

@router.put("/notifications")
async def update_notifications(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = profile_result.scalars().first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    profile.notification_preferences = payload
    await db.commit()
    return {"message": "Notification preferences updated successfully."}

@router.put("/integrations")
async def update_integrations(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_result = await db.execute(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    )
    profile = profile_result.scalars().first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    if "github_handle" in payload:
        profile.github_handle = payload["github_handle"]
    if "linkedin_profile_url" in payload:
        profile.linkedin_profile_url = payload["linkedin_profile_url"]
    if "leetcode_username" in payload:
        profile.leetcode_username = payload["leetcode_username"]

    await db.commit()
    return {"message": "Integrations updated successfully."}

@router.get("/export")
async def export_user_data(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    from app.services.account import owned_rows
    result = {"export_timestamp": datetime.now(timezone.utc).isoformat(),
              "user": {"id": current_user.id, "name": current_user.name, "email": current_user.email}}
    for table, condition in owned_rows(current_user.id):
        result[table.name] = [dict(row) for row in (await db.execute(select(table).where(condition))).mappings()]
    result["skills"] = result["user_skills"]
    return result


@router.delete("/account", status_code=status.HTTP_200_OK)
async def delete_account(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    from app.services.account import owned_rows
    from sqlalchemy import delete
    for table, condition in reversed(owned_rows(current_user.id)):
        await db.execute(table.delete().where(condition))
    await db.execute(delete(User).where(User.id == current_user.id))
    await db.commit()
    return {"message": "Account deleted successfully."}
