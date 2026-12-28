from datetime import datetime, timezone, timedelta
from uuid import UUID

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.activity import ActivityEvent
from app.models.skill import Evidence, SkillHistory
from app.models.task import Task
from app.repositories.ai_repository import AIRepository

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def account(client):
    result = await client.post("/api/v1/auth/register", json={
        "name": "Test", "email": "phase1@example.com", "password": "TestPass123!"
    })
    data = result.json()
    client.headers["Authorization"] = "Bearer " + data["token"]["access_token"]
    return UUID(data["user"]["id"])


@pytest.mark.parametrize("method", ["focus", "direct", "patch", "ai"])
async def test_single_completion(client, db_session, account, method):
    task = (await client.post("/api/v1/tasks", json={
        "title": "Practice", "estimated_minutes": 55
    })).json()
    assert task["estimated_minutes"] == 55
    tid = task["id"]
    skill = (await client.get("/api/v1/skills")).json()[0]
    linked = await client.post(f"/api/v1/skills/tasks/{tid}/assign", json={"skill_ids": [skill["id"]]})
    assert linked.status_code == 200
    path = f"/api/v1/tasks/{tid}"
    if method == "focus":
        session = (await client.post("/api/v1/focus/sessions", json={"task_id": tid})).json()
        active = (await client.get("/api/v1/focus/active")).json()
        assert active["task"]["id"] == tid
        assert datetime.fromisoformat(active["started_at"]).tzinfo
        url = "/api/v1/focus/sessions/" + session["id"] + "/finish"
        body = {"productive_seconds": 600, "distracted_seconds": 150, "mark_task_completed": True}
        assert (await client.post(url, json=body)).status_code == 200
        assert (await client.post(url, json=body)).status_code >= 400
        assert (await client.get("/api/v1/focus/active")).json() is None
        assert (await client.get(path)).json()["actual_minutes"] == 10
    elif method == "ai":
        repo = AIRepository(db_session)
        conv = await repo.create_conversation(account)
        action = await repo.create_action(account, conv.id, "COMPLETE_TASK", "TASK", UUID(tid))
        assert (await client.post(f"/api/v1/ai/actions/{action.id}/confirm")).status_code == 200
    elif method == "patch":
        assert (await client.patch(path, json={"status": "COMPLETED"})).status_code == 200
    else:
        assert (await client.post(path + "/complete")).status_code == 200

    completed = (await client.get(path)).json()
    assert completed["completed_at"]
    retry = (await client.post(path + "/complete")).json()
    assert retry["completed_at"] == completed["completed_at"]
    assert len((await db_session.scalars(select(Evidence).where(Evidence.source_id == UUID(tid)))).all()) == 1
    assert len((await db_session.scalars(select(SkillHistory))).all()) == 1
    events = (await db_session.scalars(select(ActivityEvent).where(ActivityEvent.entity_id == UUID(tid)))).all()
    assert sorted(e.event_type for e in events) == ["TASK_COMPLETED", "TASK_CREATED"]
    dashboard = (await client.get("/api/v1/dashboard")).json()
    progress = (await client.get("/api/v1/progress/productivity?days=7")).json()
    assert progress["history"][-1]["tasks_completed"] == 1
    assert progress["history"][-1]["score"] == dashboard["productivity_score"]
    if method == "focus":
        assert dashboard["productivity_score"] == 90
        assert dashboard["focus_minutes_today"] == 10


async def test_daily_scope_and_selected_schedule(client, db_session, account):
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=1)
    db_session.add(Task(user_id=account, title="Yesterday", status="COMPLETED",
                        completed_at=old, actual_minutes=80, created_at=old))
    await db_session.commit()
    later = now + timedelta(days=3)
    task = (await client.post("/api/v1/tasks", json={"title": "Later", "due_at": later.isoformat()})).json()
    dashboard = (await client.get("/api/v1/dashboard")).json()
    assert dashboard["today_tasks"] == []
    assert dashboard["productivity_score"] == dashboard["focus_minutes_today"] == 0
    assert dashboard["today_execution"]["tasks_completed"] == 0
    assert dashboard["tasks_summary"]["completed"] == 1
    params = {"schedule_date": later.date().isoformat() + "T00:00:00"}
    result = (await client.post("/api/v1/planner/auto-schedule", params=params)).json()
    assert result["date"] == later.date().isoformat()
    assert result["suggestions"][0]["task_id"] == task["id"]
    response = await client.post("/api/v1/planner", json={
        "task_id": task["id"], "start_at": now.isoformat(),
        "end_at": (now + timedelta(minutes=30)).isoformat()
    })
    assert response.status_code == 201
    data = (await client.get("/api/v1/dashboard")).json()
    assert data["today_tasks"][0]["id"] == data["schedule"][0]["task_id"] == task["id"]
    assert data["today_execution"]["schedule_count"] == 1


async def test_interview_with_matching_skill(client, db_session, account):
    await client.get("/api/v1/skills")
    session = (await client.post("/api/v1/interviews", json={
        "role_title": "Backend", "session_type": "TECHNICAL"
    })).json()
    question = next(q for q in session["questions"] if q["target_skill"] == "Python")
    result = await client.post(f"/api/v1/interviews/{session['id']}/answer", json={
        "question_id": question["id"],
        "answer": "Asyncio uses single-threaded non-blocking event loop which yields control during network I/O. "
                  "For CPU-bound tasks delegate to ProcessPoolExecutor or background worker queues."
    })
    assert result.json()["score"] >= 40
    evidence = await db_session.scalar(select(Evidence).where(Evidence.source_type == "INTERVIEW"))
    assert evidence.source_id == UUID(question["id"])


async def test_setup_capture_reminders_and_history(client, account):
    skill = (await client.get("/api/v1/skills")).json()[0]
    setup = dict(user_mode="student", target_role="Engineer", goal="Learn Python",
                 timezone="Asia/Kolkata", work_start_time="09:30", work_end_time="14:30",
                 skill_ids=[skill["id"]], preferred_sprint_minutes=35)
    response = await client.post("/api/v1/onboarding", json=setup)
    assert response.status_code == 200
    goal = response.json()["goal_id"]
    settings = (await client.get("/api/v1/settings")).json()
    assert settings["preferred_sprint_minutes"] == 35
    assert settings["timezone"] == "Asia/Kolkata"
    now = datetime.now(timezone.utc)
    tomorrow = (now + timedelta(days=2)).date()
    thought = {"text": "Practice Python and write notes", "tasks": [
        {"title": "Practice Python", "skill_ids": [skill["id"]], "goal_id": goal,
         "due_at": (now + timedelta(minutes=5)).isoformat()},
        {"title": "Write notes", "goal_id": goal}
    ]}
    result = await client.post("/api/v1/thoughts", json=thought)
    assert result.status_code == 201
    first, second = result.json()
    assert first["source"] == "THOUGHT" and second["goal_id"] == goal
    reminders = (await client.get("/api/v1/reminders")).json()
    assert reminders[0]["task_id"] == first["id"]
    await client.put("/api/v1/settings/availability", json={"execution_reminders": False})
    assert (await client.get("/api/v1/reminders")).json() == []
    events = (await client.get("/api/v1/users/activity?event_type=THOUGHT_APPROVED")).json()
    assert events[0]["description"] == thought["text"]
    assert events[0]["payload"]["tasks"] == [first["id"], second["id"]]
    suggestions = (await client.post("/api/v1/planner/auto-schedule",
        params={"schedule_date": tomorrow.isoformat()})).json()["suggestions"]
    assert len(suggestions) == 2
    assert datetime.fromisoformat(suggestions[0]["start_at"]).hour == 4
    result = await client.post("/api/v1/planner/confirm", json={"confirmed_slots": suggestions})
    assert result.json()["confirmed"] == 2
    assert len((await client.get("/api/v1/planner")).json()) == 2


async def test_atomic_approval_and_conflicts(client, account):
    result = await client.post("/api/v1/thoughts", json={
        "text": "Two identical items", "tasks": [{"title":"Run"}, {"title":" run "}]
    })
    assert result.status_code == 422
    assert (await client.get("/api/v1/tasks")).json() == []
    task = (await client.post("/api/v1/tasks", json={"title": "Walk"})).json()
    now = datetime.now(timezone.utc)
    block = dict(task_id=task["id"], start_at=now.isoformat(), end_at=(now+timedelta(hours=1)).isoformat())
    result = await client.post("/api/v1/planner/confirm", json={"confirmed_slots":[block, block]})
    assert result.status_code == 409
    assert (await client.get("/api/v1/planner")).json() == []
    assert (await client.get("/api/v1/users/activity?event_type=SCHEDULE_CREATED")).json() == []


async def test_planner_skips_oversized_tasks_and_respects_bookings(client, account):
    for title, minutes in [("Long", 800), ("Short", 30), ("Next", 35)]:
        await client.post("/api/v1/tasks", json={"title":title, "estimated_minutes":minutes})
    date = (datetime.now(timezone.utc)+timedelta(days=3)).date().isoformat()
    route = "/api/v1/planner/auto-schedule?schedule_date=" + date
    plan = (await client.post(route)).json()
    assert plan["is_overloaded"] and len(plan["suggestions"]) == 2
    slot = plan["suggestions"][0]
    assert (await client.post("/api/v1/planner", json=slot)).status_code == 201
    new = (await client.post(route)).json()["suggestions"]
    assert len(new) == 1 and new[0]["start_at"] >= slot["end_at"]
