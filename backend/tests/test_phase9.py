from datetime import datetime, timezone
from uuid import UUID
from cryptography.fernet import Fernet
import pytest
from app.core.config import settings
from app.models.user import User
from app.services import connections
from app import worker

pytestmark = pytest.mark.asyncio
prefix = "/api/v1/connections/"


async def test_google_calendar_and_worker(client, db_session, monkeypatch):
    for key,value in dict(CONNECTION_KEY=Fernet.generate_key().decode(),GOOGLE_CLIENT_ID="test",
                          GOOGLE_CLIENT_SECRET="test", SMTP_HOST="test.invalid").items():
        monkeypatch.setattr(settings,key,value)
    async def request(method,url,*args,**kwargs):
        if url.endswith("userinfo"):
            return dict(email_verified=True, sub="unique",name="Test", email="calendar@example.org")
        if url.endswith("freeBusy"):
            return {"calendars":{"primary":{"busy":[dict(start="2030-05-01T10:00:00Z",end="2030-05-01T11:00:00Z")]}}}
        return {"access_token":"test-token","refresh_token":"secret-refresh"}
    monkeypatch.setattr(connections,"request",request)
    async def auth(name):
        start = (await client.post(prefix+name+"/start")).json()
        assert "code_challenge=" in start["url"]
        return await client.post(prefix+name+"/finish",json={"state":start["state"],"code":"example"})
    assert (await client.post(prefix+"login/finish",json=dict(state="bad",code="bad"))).status_code==400
    token = (await auth("login")).json()["access_token"]
    client.headers["Authorization"] = "Bearer "+token
    assert (await auth("google")).is_success
    assert (await client.post(prefix+"google/sync")).is_success
    assert "secret-refresh" not in (await client.get("/api/v1/settings/export")).text
    task = (await client.post("/api/v1/tasks",json={"title":"Review"})).json()
    block = dict(task_id=task["id"],start_at="2030-05-01T10:30:00Z",end_at="2030-05-01T11:30:00Z")
    assert (await client.post("/api/v1/planner",json=block)).status_code == 409
    await client.delete(prefix+"google")
    assert (await client.post("/api/v1/planner",json=block)).is_success
    await client.put(prefix+"automation",json=dict(daily=True,email=True))
    sent = []
    monkeypatch.setattr(worker,"deliver",lambda *args: sent.append(args))
    user = await db_session.get(User, UUID(task["user_id"]))
    for _ in range(2):
        await worker.run_user(db_session,user,datetime(2030,5,1,12,tzinfo=timezone.utc))
    assert len(sent)==1
    assert sent[0][0]=="email"


async def test_microsoft_pagination(monkeypatch):
    async def request(method,url,*args,**kwargs):
        if method=="POST":
            return {"access_token":"example","refresh_token":"rotated"}
        return {"value":[{"start":{"dateTime":"2030-05-02T10:30:00"},"end":{"dateTime":"2030-05-02T11:00:00"},
                          "showAs":"busy","isCancelled":False}]}
    monkeypatch.setattr(connections,"request",request)
    link={"refresh":"example"}
    await connections.sync_calendar("microsoft",link)
    assert link["refresh"]=="rotated" and len(link["busy"])==1
