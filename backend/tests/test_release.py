from io import BytesIO
from zipfile import ZipFile
import pytest
import httpx
from sqlalchemy import select
from app.models.job import JobPosting
from app.services import recovery
from app.core.config import settings

pytestmark = pytest.mark.asyncio
api = "/api/v1/"


async def register(client, name="tester"):
    response = await client.post(api + "auth/register", json={
        "email": name + "@example.com", "name": name, "password": "Password123!"})
    tokens = response.json()["token"]
    client.headers["Authorization"] = "Bearer " + tokens["access_token"]
    return tokens


async def test_recovery(client, monkeypatch):
    tokens = await register(client)
    sent = []
    monkeypatch.setattr(settings, "SMTP_HOST", "mock.invalid")
    monkeypatch.setattr(recovery, "deliver", lambda email, token: sent.append(token))
    for email in ["missing", "tester", "tester"]:
        result = await client.post(api+"auth/forgot-password", json={"email": email+"@example.com"})
        assert result.status_code == 200 and list(result.json()) == ["message"]
    assert len(sent) == 1
    data = {"token": sent[0], "password": "NewTestPassword!"}
    for status in [200, 400]:
        assert (await client.post(api+"auth/reset-password", json=data)).status_code == status
    assert (await client.get(api+"auth/me")).status_code == 401
    assert (await client.post(api+"auth/refresh", json=tokens)).status_code == 401
    result = await client.post(api+"auth/login", json={"email": "tester@example.com", "password": data["password"]})
    client.headers["Authorization"] = "Bearer " + result.json()["token"]["access_token"]
    assert (await client.post(api+"auth/change-password", json={
        "current_password": data["password"], "password": "ThirdPassword!"})).status_code == 200
    assert (await client.get(api+"auth/me")).status_code == 401


async def test_private_jobs_export_and_delete(client, db_session):
    await register(client)
    job = dict(title="Developer", company="Test", source_url="https://example.com",
               description="We use React and SQL")
    post = (await client.post(api+"jobs", json=job)).json()
    assert (await client.post(api+"jobs", json=job)).status_code == 409
    record = (await client.post(api+"jobs/applications", json={"job_id": post["id"]})).json()
    path = api+"jobs/applications/"+record["id"]
    note = dict(notes="check", follow_up_at="2030-01-01")
    assert (await client.patch(path, json=note)).json()["follow_up_at"] == note["follow_up_at"]
    version = dict(title="My draft", target_role="Developer", raw_text="Skills\nReact", job_id=post["id"])
    resume = (await client.post(api+"resume", json=version)).json()
    assert resume["ats_score"] == 30
    export = (await client.get(api+"settings/export")).json()
    assert len(export["application_events"]) == 2 and export["resume_suggestions"]
    assert "password_hash" not in str(export) and "reset_digest" not in str(export)
    owner = client.headers["Authorization"]
    await register(client, "second")
    second = client.headers["Authorization"]
    assert (await client.get(api+"jobs")).json() == []
    assert (await client.patch(path, json=note)).status_code == 404
    assert (await client.post(api+"resume", json=version)).status_code == 404
    assert (await client.post(api+"jobs", json=job)).status_code == 201
    client.headers["Authorization"] = owner
    assert (await client.delete(api+"settings/account")).status_code == 200
    assert (await client.get(api+"auth/me")).status_code == 401
    client.headers["Authorization"] = second
    assert len((await client.get(api+"jobs")).json()) == 1
    assert len((await db_session.scalars(select(JobPosting))).all()) == 1


async def test_uploads_and_board(client, monkeypatch):
    await register(client)
    doc = BytesIO()
    with ZipFile(doc, "w") as z:
        z.writestr("word/document.xml", "<doc><p><t>Python developer</t></p></doc>")
    result = await client.post(api+"resume/parse", files={"file": ("input.docx", doc.getvalue())})
    assert result.json()["text"] == "Python developer"
    for content, status in [(b"bad", 422), (b"x"*3100001, 413)]:
        result = await client.post(api+"resume/parse", files={"file": ("input.pdf", content)})
        assert result.status_code == status
    async def mock(request):
        assert request.url.host == "boards-api.greenhouse.io"
        return httpx.Response(200, json={"jobs": [{"content": "&lt;p&gt;Python&lt;/p&gt;",
            "title": "Developer", "absolute_url": "https://example.com/job"}]})
    factory = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: factory(transport=httpx.MockTransport(mock), **kw))
    assert (await client.get(api+"jobs/board/example")).json()[0]["description"] == "Python"
    assert (await client.get(api+"jobs")).json() == []


async def test_readiness_and_interview(client):
    assert (await client.get("/health/ready")).status_code == 200
    await register(client)
    session = (await client.post(api+"interviews", json={
        "role_title": "Data Analyst", "session_type": "BEHAVIORAL", "difficulty": "HARD"})).json()
    path = api+"interviews/"+session["id"]
    for _ in range(3):
        prompt = next(q for q in session["questions"] if not q["user_answer"])
        assert prompt["difficulty"] == "HARD"
        data = {"answer": "I explained my action and result to the team.", "question_id": prompt["id"]}
        assert (await client.post(path+"/answer", json=data)).status_code == 200
        assert (await client.post(path+"/answer", json=data)).status_code == 409
        session = (await client.get(path)).json()
    assert session["status"] == "COMPLETED" and session["overall_score"] > 0
    assert session["summary_feedback"]

async def test_pdf_extraction(client):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

    await register(client)
    doc = PdfWriter()
    page = doc.add_blank_page(width=400, height=300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 14 Tf 20 200 Td (Skills Python) Tj ET")
    page.replace_contents(stream)
    data = BytesIO()
    doc.write(data)
    response = await client.post(api+"resume/parse", files={"file": ("example.pdf", data.getvalue())})
    assert response.json()["text"] == "Skills Python"


async def test_production_config_and_all_roles():
    from app.core.config import Settings
    from app.services.catalog import ROLES
    from app.repositories.interview_repository import prompts
    for role in ROLES:
        assert len(list(prompts(role, "TECHNICAL", "HARD"))) == 2
    params = dict(_env_file=None, ENVIRONMENT="production", JWT_SECRET="test-only"*6,
                  DATABASE_URL="postgresql+asyncpg://postgres/db", APP_ORIGIN="https://example.org",
                  SMTP_HOST="example.org", SMTP_USER="test", SMTP_FROM="test@example.org", SMTP_PASSWORD="test")
    assert Settings(**params).BACKEND_CORS_ORIGINS == ["https://example.org"]
    for bad in [{"SMTP_HOST": ""}, {"APP_ORIGIN": "http://example.org"}, {"JWT_SECRET": "short"}]:
        with pytest.raises(ValueError):
            Settings(**(params | bad))
