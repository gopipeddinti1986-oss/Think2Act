from datetime import datetime, timedelta, timezone
import pytest

pytestmark = pytest.mark.asyncio
root = "/api/v1/"


async def register(client, name="alpha"):
    res = await client.post(root+"auth/register", json=dict(name=name, email=name+"@example.org", password="Testing123!"))
    client.headers["Authorization"] = "Bearer "+res.json()["token"]["access_token"]


async def post(client, route, **data):
    result = await client.post(root+route, json=data)
    assert result.is_success, result.text
    return result.json()


async def test_work_tree(client):
    await register(client)
    goal = await post(client, "goals", title="Release")
    url = root+"goals/"+goal["id"]
    assert (await client.patch(url, json=dict(start_date="2030-05-01", target_date="2029-01-01"))).status_code == 422
    assert (await client.patch(url, json=dict(title="Spring"))).json()["title"] == "Spring"
    parent = await post(client, "tasks", title="Build", goal_id=goal["id"], milestone=True)
    child = await post(client, "tasks", title="Design", parent_id=parent["id"])
    first = await post(client, "tasks", title="Read")
    path = root+"tasks/"+child["id"]
    assert (await client.patch(path, json={"dependencies":[parent["id"]]})).status_code == 409
    skill = (await client.get(root+"skills")).json()[0]["id"]
    data = dict(title="Wireframe", dependencies=[first["id"]], skill_ids=[skill], estimated_minutes=75)
    assert (await client.patch(path, json=data)).json()["title"] == "Wireframe"
    assert (await client.get(path+"/skills")).json() == [skill]
    for item in [parent, child]:
        assert (await client.post(root+"tasks/"+item["id"]+"/complete")).status_code == 409
    for item in [first, child, parent]:
        await post(client, "tasks/"+item["id"]+"/complete")
    assert (await client.get(url)).json()["calculated_progress"] == 100
    assert (await client.get(root+"search?q=wireframe")).json()[0]["id"] == child["id"]
    await register(client, "other")
    assert (await client.get(root+"search?q=wireframe")).json() == []
    assert (await client.patch(path, json=dict(title="Private"))).status_code == 404
    assert (await client.post(root+"tasks", json=dict(title="New", dependencies=[first["id"]]))).status_code == 404


@pytest.mark.parametrize("frequency,expected", [("DAILY","2030-02-01"),("WEEKLY","2030-02-07"),("MONTHLY","2030-02-28")])
async def test_repeat_once(client, frequency, expected):
    await register(client)
    item = await post(client, "tasks", title="Review", recurrence=frequency, due_at="2030-01-31T09:00:00Z")
    for _ in range(2):
        await post(client, "tasks/"+item["id"]+"/complete")
    tasks = (await client.get(root+"tasks")).json()
    assert len(tasks) == 2
    successor = next(t for t in tasks if t["status"] == "TODO")
    assert successor["due_at"].startswith(expected)
    assert successor["actual_minutes"] == 0


async def test_move_missed(client):
    await register(client)
    item = await post(client, "tasks", title="Review")
    def slot(days):
        start = datetime.now(timezone.utc)+timedelta(days=days)
        return dict(start_at=start.isoformat(), end_at=(start+timedelta(hours=1)).isoformat())
    block = await post(client, "planner", task_id=item["id"], **slot(-1))
    reserved = slot(2)
    await post(client, "planner", task_id=item["id"], **reserved)
    assert (await client.get(root+"missed-blocks")).json()[0]["id"] == block["id"]
    path = root+"planner/"+block["id"]
    assert (await client.patch(path, json=reserved)).status_code == 409
    assert (await client.patch(path, json=slot(3))).json()["id"] == block["id"]
    assert (await client.get(root+"missed-blocks")).json() == []


async def test_recommendation_and_review(client):
    await register(client)
    decision = await post(client, "decisions", title="Choose", options=["A","B"], criteria=[
        dict(name="Low risk",weight=4),dict(name="Ease",weight=1)])
    path = "decisions/"+decision["id"]
    a,b = [o["id"] for o in decision["options"]]
    criterion = decision["criteria"][0]["id"]
    for option, expected in [(a,a),(b,None)]:
        result = await post(client,path+"/score",option_id=option,criterion_id=criterion,score=9)
        assert result["recommended_option_id"] == expected
    data = dict(chosen_option_id=b, outcome="Better fit", review_date="2030-05-12")
    assert (await client.patch(root+path+"/outcome", json=data)).json()["status"] == "REVIEWED"
    assert (await client.get(root+path)).json()["outcome"] == data["outcome"]
    await register(client,"second")
    assert (await client.patch(root+path+"/outcome", json=data)).status_code == 404
