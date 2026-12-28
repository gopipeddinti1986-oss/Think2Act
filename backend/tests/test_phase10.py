import base64
from io import BytesIO
from docx import Document
import pytest
from app.api.v1 import career
from app.services.postings import Posting


@pytest.mark.asyncio
async def test_career_loop(client,monkeypatch):
    root="/api/v1/"
    res = await client.post(root+"auth/register",json=dict(name="Dev",email="career@example.org",password="Testing123!"))
    client.headers["Authorization"]="Bearer "+res.json()["token"]["access_token"]
    async def mock(name):
        return [Posting(title="Developer",company="Test",location="London",
                source_url="https://example.org/jobs/one",description="Docker and Python")]
    monkeypatch.setattr(career,"board",mock)
    await client.get(root+"skills")
    assert (await client.put(root+"career/preferences",json={"boards":["sample"],"location":"London"})).is_success
    for expected in [1,0]:
        assert (await client.post(root+"career/discover")).json()["added"]==expected
    job = (await client.get(root+"jobs")).json()[0]
    assert job["fit_score"]>=30 and job["preference_matches"]==["location"]
    assert len((await client.post(root+"career/practice/job/"+job["id"])).json())==2
    session=(await client.post(root+"interviews",json={"job_id":job["id"]})).json()
    assert "Docker & Containers" in [q["target_skill"] for q in session["questions"]]
    answer=session["questions"][0]["id"]
    await client.post(root+"interviews/"+session["id"]+"/answer",json=dict(question_id=answer,answer="My example"))
    assert (await client.post(root+"career/feedback/"+answer)).json()["mode"]=="local"
    assert (await client.post(root+"career/practice/answer/"+answer)).is_success
    version=(await client.post(root+"resume",json=dict(job_id=job["id"],title="Review",target_role="Dev",
                                              raw_text="Skills\nPython"))).json()
    assert version["job_id"]==job["id"]
    rows=(await client.get(root+"career/alignment/"+version["id"])).json()
    assert [r["name"] for r in rows if r["mentioned"]]==["Python"]
    file=(await client.get(root+"career/document/"+version["id"])).json()["content"]
    assert Document(BytesIO(base64.b64decode(file))).paragraphs[-1].text=="Python"
