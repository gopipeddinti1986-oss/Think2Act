import pytest
from app.metrics import report


@pytest.mark.asyncio
async def test_beta_privacy(client,db_session):
    url = "/api/v1/beta/feedback"
    assert (await client.post(url,json={})).status_code in (401,403)
    auth = await client.post("/api/v1/auth/register",json=dict(name="Beta",email="beta@example.org",password="Testing123!"))
    client.headers["Authorization"]="Bearer "+auth.json()["token"]["access_token"]
    assert (await client.post(url,json=dict(topic="Bug",message="   "))).status_code==422
    assert (await client.post(url,json=dict(topic="Accessibility",message="Example feedback"))).status_code==201
    aggregate = await report(db_session)
    assert aggregate["BETA_FEEDBACK"]==dict(events=1,accounts=1)
    assert "Example feedback" not in str(aggregate)
    assert "Example feedback" in (await client.get("/api/v1/settings/export")).text
    await client.delete("/api/v1/settings/account")
    assert "BETA_FEEDBACK" not in await report(db_session)
