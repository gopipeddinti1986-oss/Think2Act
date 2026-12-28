import pytest


@pytest.mark.asyncio
async def test_review_and_roadmap(client):
    res = await client.post("/api/v1/auth/register", json=dict(name="Coach",email="coach8@example.org",password="Testing123!"))
    client.headers["Authorization"] = "Bearer "+res.json()["token"]["access_token"]
    prefix = "/api/v1/ai/"
    settings = dict(memory="Prefer examples",permission="advice",local_only=True,daily_minutes=60)
    assert (await client.put(prefix+"preferences",json=settings)).status_code == 200
    assert (await client.get(prefix+"review")).json()["settings"] == settings
    async def ask():
        return (await client.post(prefix+"chat",json={"message":"Create a roadmap"})).json()["proposed_actions"]
    assert not await ask()
    await client.put(prefix+"preferences",json=dict(settings,permission="proposals"))
    action = (await ask())[0]
    assert action["action_type"] == "CREATE_ROADMAP"
    assert not (await client.get("/api/v1/learning/paths")).json()
    link = prefix+"actions/"+action["id"]+"/confirm"
    await client.put(prefix+"preferences",json=settings)
    assert (await client.post(link)).status_code == 403
    await client.put(prefix+"preferences",json=dict(settings,permission="proposals"))
    assert (await client.post(link)).is_success
    assert len((await client.get("/api/v1/learning/paths")).json()) == 1
