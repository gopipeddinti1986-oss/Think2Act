import time
from unittest.mock import AsyncMock
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jose import jwt, jwk
from app import scheduler as s
from app.core.config import settings


@pytest.mark.asyncio
async def test_scheduler(client, monkeypatch):
    monkeypatch.setattr(settings, "VERCEL_ENV", "production")
    monkeypatch.setattr(settings, "APP_ORIGIN", "https://think2-act.vercel.app")
    run = AsyncMock(return_value=False)
    monkeypatch.setattr(s.worker, "process_accounts", run)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = jwk.construct(key.public_key(), "RS256").to_dict()
    monkeypatch.setattr(s, "signing_keys", AsyncMock(return_value={"keys":[public]}))
    claims = dict(repository_id="1354181082", repository_visibility="public",
                  workflow_ref=s.WORKFLOW, ref="refs/heads/main", event_name="schedule",
                  iss=s.ISSUER, aud=s.AUDIENCE, exp=int(time.time())+60, iat=int(time.time()))
    url = "/api/v1/scheduled"
    assert (await client.post(url)).status_code == 403
    for changes in [{"aud":"other"}, {"event_name":"pull_request"}, {"repository_id":"2"},
                    {"workflow_ref":"other"}, {"exp":1}, {"repository_visibility":"private"}, {}]:
        token = jwt.encode({**claims, **changes}, key, algorithm="RS256")
        r = await client.post(url, headers={"Authorization":"Bearer "+token})
        assert r.status_code == (403 if changes else 200)
    run.assert_awaited_once()


@pytest.mark.asyncio
async def test_push(client, monkeypatch):
    from cryptography.fernet import Fernet
    for k, v in dict(CONNECTION_KEY=Fernet.generate_key().decode(), VAPID_PUBLIC_KEY="test",
                     VAPID_PRIVATE_KEY="credential").items():
        monkeypatch.setattr(settings, k, v)
    r = await client.post("/api/v1/auth/register", json=dict(name="Test",email="test@example.org",password="Testing123!"))
    client.headers["Authorization"] = "Bearer " + r.json()["token"]["access_token"]
    url = "/api/v1/connections/push"
    data = dict(endpoint="https://example.org", keys={"auth":"a","p256dh":"b"})
    assert (await client.post(url,json=data)).status_code == 422
    data["endpoint"] = "https://fcm.googleapis.com/fcm/send/test"
    assert (await client.post(url,json=data)).status_code == 200
    assert "push" in (await client.get("/api/v1/connections")).json()["links"]
    assert (await client.delete(url)).status_code == 200
