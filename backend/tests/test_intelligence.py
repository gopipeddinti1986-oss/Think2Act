"""No network access or provider credentials needed."""
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.core.config import settings
from app.models.skill import Evidence

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def api(client, monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "mock")
    response = await client.post("/api/v1/auth/register", json={
        "name":"Tester", "email":"intel@example.com", "password":"ExamplePass123!"
    })
    client.headers["Authorization"] = "Bearer " + response.json()["token"]["access_token"]
    return client


@pytest.mark.parametrize("provider", ["openai", "groq", "gemini"])
async def test_provider_contract_and_approval(api, monkeypatch, provider):
    monkeypatch.setattr(settings, "AI_PROVIDER", provider)
    monkeypatch.setattr(settings, "AI_API_KEY", "local-test-placeholder")
    monkeypatch.setattr(settings, "AI_MODEL", "test-model")
    goal = (await api.post("/api/v1/goals", json={"title":"Learn APIs"})).json()
    args = {"title":"Write one API test", "estimated_minutes":25, "goal_id":goal["id"]}

    real = httpx.AsyncClient.post

    async def simulated(self, url, **kwargs):
        if self is api:
            return await real(self, url, **kwargs)
        body = kwargs["json"]
        assert "Learn APIs" in json.dumps(body)
        assert "intel@example.com" not in json.dumps(body)
        assert "local-test-placeholder" not in url
        if provider == "gemini":
            assert kwargs["headers"]["x-goog-api-key"] == "local-test-placeholder"
            return httpx.Response(200, json={
                "candidates":[{"content":{"parts":[{"functionCall":{"name":"create_task","args":args}}]}}],
                "usageMetadata":{"totalTokenCount":123}
            })
        assert kwargs["headers"]["Authorization"] == "Bearer local-test-placeholder"
        assert body["model"] == "test-model"
        return httpx.Response(200, json={"choices":[{"message":{"tool_calls":[
            {"function":{"name":"create_task","arguments":json.dumps(args)}},
            {"function":{"name":"schedule_task","arguments":"{}"}},
            {"function":{"name":"create_task","arguments":'{"title":"Invalid","estimated_minutes":-1}'}}
        ]}}],"usage":{"total_tokens":123}})

    monkeypatch.setattr(httpx.AsyncClient, "post", simulated)
    res = await api.post("/api/v1/ai/breakdown", json={"message":"Break this project down"})
    assert res.status_code == 200
    assert len(res.json()["drafts"]) == 1
    assert res.json()["drafts"][0]["goal_title"] == "Learn APIs"
    chat = (await api.post("/api/v1/ai/chat", json={"message":"Propose a task"})).json()
    assert len(chat["proposed_actions"]) == 1
    assert (await api.get("/api/v1/tasks")).json() == []
    usage = (await api.get("/api/v1/ai/usage")).json()
    assert usage["tokens"] == 246 and usage["last_mode"] == provider
    path = "/api/v1/ai/actions/" + chat["proposed_actions"][0]["id"]
    assert (await api.post(path + "/confirm")).status_code == 200
    assert (await api.post(path + "/confirm")).status_code >= 400
    assert (await api.post(path + "/reject")).status_code == 409
    created = (await api.get("/api/v1/tasks")).json()
    assert len(created)==1 and created[0]["goal_id"] == goal["id"]


async def test_provider_outage_and_limit(api, monkeypatch):
    monkeypatch.setattr(settings, "AI_PROVIDER", "openai")
    monkeypatch.setattr(settings, "AI_API_KEY", "local-test-placeholder")
    monkeypatch.setattr(settings, "AI_DAILY_LIMIT", 1)
    real = httpx.AsyncClient.post

    async def outage(self, url, **kwargs):
        if self is api:
            return await real(self, url, **kwargs)
        raise httpx.ReadTimeout("simulated")
    monkeypatch.setattr(httpx.AsyncClient, "post", outage)
    body = {"message":"Review my productivity"}
    resp = (await api.post("/api/v1/ai/chat", json=body)).json()
    assert "unavailable" in resp["reply"]
    assert (await api.post("/api/v1/ai/breakdown", json=body)).status_code == 429


async def test_local_planner_and_completion(api):
    task = (await api.post("/api/v1/tasks", json={"title":"Code review","estimated_minutes":25})).json()
    plan = (await api.post("/api/v1/ai/chat", json={"message":"Schedule Code review"})).json()
    slot = plan["proposed_actions"][0]
    assert slot["payload"]["task_id"] == task["id"]
    start, end = [datetime.fromisoformat(slot["payload"][k]) for k in ("start_at","end_at")]
    assert start > datetime.now(timezone.utc) and end-start == timedelta(minutes=25)
    assert (await api.get("/api/v1/planner")).json() == []
    assert (await api.post("/api/v1/ai/actions/"+slot["id"]+"/confirm")).status_code == 200
    assert len((await api.get("/api/v1/planner")).json()) == 1
    followup = {"message":"Complete Code review", "conversation_id":plan["conversation_id"]}
    proposal = (await api.post("/api/v1/ai/chat", json=followup)).json()["proposed_actions"][0]
    assert proposal["action_type"] == "COMPLETE_TASK"
    assert (await api.post("/api/v1/ai/actions/"+proposal["id"]+"/reject")).status_code == 200
    assert (await api.get("/api/v1/tasks")).json()[0]["status"] == "TODO"


async def test_role_gap_and_milestone_completion(api, db_session):
    roles = (await api.get("/api/v1/roles")).json()
    assert len(roles) >= 9
    role = next(r for r in roles if r["name"]=="Data Analyst")
    await api.put("/api/v1/settings/career", json={"target_role":role["name"]})
    report = (await api.get("/api/v1/skills/gaps")).json()
    assert report["role_id"] == role["id"]
    path = (await api.post("/api/v1/learning/paths/generate",json={})).json()
    first = path["items"][0]
    assert first["skill_id"] == report["gaps"][0]["skill_id"]
    url = "/api/v1/learning/items/"+first["id"]
    task = (await api.post(url+"/convert-to-task")).json()["task"]
    assert (await api.post(url+"/convert-to-task")).json()["task"]["id"] == task["id"]
    assert task["source"] == "LEARNING"
    assert (await api.post("/api/v1/tasks/"+task["id"]+"/complete")).status_code == 200
    assert (await api.post(url+"/complete")).json()["status"]=="COMPLETED"
    assert (await api.get("/api/v1/learning/paths")).json()[0]["items"][0]["task_id"] == task["id"]
    assert len((await db_session.scalars(select(Evidence))).all()) == 1
    new = (await api.get("/api/v1/skills/gaps")).json()
    assert new["overall_readiness"] > report["overall_readiness"]
    assert (await api.get("/api/v1/dashboard")).json()["role_name"] == "Data Analyst"


@pytest.mark.parametrize("platform", ["github","codeforces"])
async def test_public_import_preview_and_repeat(api, monkeypatch, platform):
    real = httpx.AsyncClient.get

    async def simulated(self, url, **kwargs):
        if self is api:
            return await real(self, url, **kwargs)
        repo = dict(id=123, fork=False, size=12, owner={"login":"alice"}, language="Python",
                    full_name="alice/api", html_url="https://github.com/alice/api")
        row = dict(verdict="OK",problem={"contestId":500,"index":"B","name":"Arrays"})
        result = [repo,{**repo,"fork":True}] if platform=="github" else {
            "status":"OK","result":[row,row,{**row,"verdict":"WRONG_ANSWER"}]}
        return httpx.Response(200,json=result,request=httpx.Request("GET",url))

    monkeypatch.setattr(httpx.AsyncClient, "get", simulated)
    body = {"handle":"alice","platform":platform}
    items = (await api.post("/api/v1/imports/preview", json=body)).json()["items"]
    assert len(items)==1 and not items[0]["imported"]
    assert (await api.get("/api/v1/evidence")).json() == []
    body["selected"] = [items[0]["key"]]
    for count in (1,0):
        assert (await api.post("/api/v1/imports/apply", json=body)).json()["added"] == count
    assert len((await api.get("/api/v1/evidence")).json()) == 1


async def test_self_reported_practice(api):
    data = {"platform":"leetcode", "handle":"self", "links":"https://leetcode.com/problems/two-sum/"}
    preview = await api.post("/api/v1/imports/preview", json=data)
    assert preview.json()["items"][0]["key"] == "two-sum"
    data["selected"] = ["two-sum"]
    assert (await api.post("/api/v1/imports/apply", json=data)).json()["added"] == 1
    assert (await api.post("/api/v1/imports/apply", json=data)).json()["added"] == 0
    data["links"] = "https://example.org/unrelated"
    assert (await api.post("/api/v1/imports/apply", json=data)).status_code == 422
