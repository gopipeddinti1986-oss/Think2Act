"""Run manually with Playwright after building the frontend with VITE_API_URL=/api/v1."""
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time

from alembic import command
from alembic.config import Config
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright
import uvicorn


def exercise(browser, base):
    page = browser.new_page()
    page.set_default_timeout(12000)
    issues = []
    page.on("pageerror", lambda error: issues.append(str(error)))
    page.on("response", lambda r: issues.append((r.status, r.url)) if r.status >= 400 else None)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    try:
        page.goto(base + "/")
        page.get_by_text("Next step",exact=True).wait_for()
        page.set_viewport_size({"width":360,"height":780})
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.get_by_text("Next step",exact=True).focus()
        page.keyboard.press("Enter")
        page.set_viewport_size({"width":1280,"height":900})
        page.get_by_text("Find time for the work").wait_for()
        page.get_by_text("Create your workspace",exact=True).click()
        page.locator('input[type=text]').fill("Demo")
        page.locator('input[type=email]').fill("browser@example.com")
        page.locator('input[type=password]').fill("ExamplePass123!")
        page.locator('button[type=submit]').click()
        page.get_by_label("Target role").fill("Backend Developer")
        page.get_by_label("First goal").fill("Learn APIs")
        page.get_by_text("Continue", exact=True).click()
        page.get_by_text("Save and capture a thought").click()
        page.get_by_label("Thought", exact=True).fill("I need to study Python and finish my project")
        page.get_by_text("Generate tasks").click()
        page.get_by_label("Action", exact=True).last.fill("Write a README")
        page.get_by_label("Deadline").first.fill("2025-01-01T12:00")
        page.get_by_text("Approve and save 2").click()
        page.get_by_text("Schedule", exact=True).first.wait_for()
        page.get_by_role("button", name="Reminders", exact=True).click()
        page.get_by_text("Overdue", exact=False).first.wait_for()
        page.get_by_text("Close", exact=True).click()
        page.get_by_text("Schedule", exact=True).first.click()
        page.get_by_text("Lock Time Block").click()
        page.get_by_label("Move to date").fill("2035-04-15")
        page.locator('button[draggable=true]').first.drag_to(page.get_by_role("button", name="14:00", exact=True))
        page.get_by_text("02:00 PM", exact=False).first.wait_for()
        page.get_by_text("Focus Now").first.click()
        page.get_by_text("Start Focus Session").click()
        page.get_by_text("I'm Distracted", exact=True).click()
        page.reload()
        page.get_by_text("Back to Focus", exact=True).click()
        page.get_by_text("End Session").click()
        page.get_by_text("Save & Update Progress").click()
        page.get_by_text("Start Focus Session").wait_for()
        page.get_by_text("History", exact=True).first.click()
        page.get_by_text("Completed Task: study Python", exact=True).wait_for()
        page.goto(base + "/progress")
        page.get_by_text("Average Productivity").wait_for()
        page.goto(base + "/ai")
        page.get_by_placeholder("Ask for advice", exact=False).fill("Create task Review database indexes")
        page.get_by_text("Send", exact=True).click()
        page.get_by_text("Confirm", exact=True).click()
        page.get_by_text("Applied", exact=True).wait_for()
        page.get_by_text("New Session", exact=True).click()
        page.get_by_text("How can I accelerate your execution today?", exact=True).wait_for()
        page.goto(base + "/learning")
        page.get_by_text("Build Learning Roadmap").click()
        page.get_by_text("Create Task", exact=True).first.click()
        page.get_by_text("Mark Done", exact=True).first.click()
        page.get_by_text("Evidence Recorded", exact=True).first.wait_for()
        page.goto(base + "/skills")
        page.get_by_text("Import public coding activity", exact=True).click()
        page.get_by_label("Public handle").wait_for()
        page.locator("details select").select_option("leetcode")
        page.locator("details textarea").fill("https://leetcode.com/problems/two-sum/")
        page.get_by_text("Preview", exact=True).click()
        page.get_by_role("checkbox", name="Two Sum").check()
        page.get_by_text("Import selected (1)", exact=True).click()
        page.get_by_text("Imported 1 records", exact=False).wait_for()
        page.set_viewport_size({"width":390, "height":844})
        page.goto(base + "/dashboard")
        page.get_by_text("Today's Schedule", exact=True).wait_for()
        page.get_by_text("Thought", exact=True).first.click()
        page.get_by_label("Thought", exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.get_by_label("Thought", exact=True).fill("Review arrays and test sorting")
        page.get_by_text("Ask coach", exact=False).first.click()
        page.get_by_text("Approve and save 2").wait_for()
        import httpx
        from concurrent.futures import ThreadPoolExecutor
        headers = {"Authorization": "Bearer " + page.evaluate("localStorage.getItem('t2a_token')")}
        with httpx.Client(base_url=base, headers=headers, timeout=10) as client:
            def check(i):
                result = client.get(["/health/ready", "/api/v1/auth/me", "/api/v1/jobs"][i % 3])
                result.raise_for_status()
                return result.elapsed.total_seconds()
            with ThreadPoolExecutor(max_workers=4) as pool:
                times = sorted(pool.map(check, range(60)))
                print(f"60 reads, concurrency 4, p95 {times[56]*1000:.0f} ms")
                assert times[56] < 3
        page.goto(base + "/jobs")
        page.get_by_label("Job title").fill("Developer")
        page.get_by_label("Company", exact=True).fill("Example")
        page.get_by_label("Job description").fill("Python, SQL and FastAPI")
        page.get_by_text("Save listing", exact=True).click()
        page.get_by_text("Track application", exact=True).click()
        page.get_by_label("Notes", exact=True).fill("Call on Friday")
        page.get_by_text("Save follow-up", exact=True).click()
        page.get_by_text("History (2)").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.get_by_text("Tailor résumé").click()
        page.locator("textarea").first.fill("Skills\nPython\nExperience\nBuilt API tests")
        page.get_by_text("Save and score version").click()
        page.get_by_text("Download saved text").wait_for()
        with page.expect_download() as download:
            page.get_by_text("Download DOCX",exact=True).click()
        assert download.value.suggested_filename=="resume.docx"
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.goto(base + "/interviews")
        page.get_by_text("Start interview", exact=True).click()
        for remaining in [2, 1, 0]:
            page.get_by_label("Your answer").first.fill("I tested a change because the result matters.")
            with page.expect_response(lambda r: r.url.endswith("/answer")):
                page.get_by_text("Submit answer", exact=True).first.click()
            if remaining == 2:
                page.get_by_text("Follow-up on", exact=False).first.wait_for()
            page.wait_for_function("n => document.querySelectorAll('textarea').length === n", arg=remaining)
        page.get_by_text("Practice report", exact=False).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.goto(base + "/decisions")
        page.get_by_text("Create goal and roadmap").first.click()
        page.get_by_text("View roadmap", exact=True).wait_for()
        page.get_by_label("Decision title").fill("My path")
        page.get_by_label("Criterion 1").fill("Learning potential")
        page.get_by_label("Option A").fill("Backend")
        page.get_by_label("Option B").fill("Frontend")
        page.get_by_text("Save comparison", exact=True).click()
        page.get_by_text("Turn into goal", exact=True).first.click()
        page.get_by_text("View saved goal").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.get_by_label("Your choice").select_option(index=1)
        page.get_by_label("Outcome and lessons").fill("A good fit")
        page.get_by_text("Save outcome", exact=True).click()
        page.get_by_text("Outcome recorded", exact=False).wait_for()
        page.goto(base + "/goals")
        page.get_by_text("Edit goal", exact=True).first.click()
        dialog = page.get_by_role("dialog")
        dialog.get_by_label("Title", exact=True).fill("Personal growth")
        dialog.get_by_text("Save goal", exact=True).click()
        page.get_by_text("Personal growth", exact=True).first.wait_for()
        page.get_by_text("Add milestone", exact=True).first.click()
        dialog.get_by_label("Title", exact=True).fill("Publish assignment")
        dialog.get_by_text("Save task", exact=True).click()
        page.get_by_text("Publish assignment", exact=True).first.wait_for()
        page.goto(base + "/tasks")
        page.get_by_label("Sort tasks").select_option("Title")
        card = page.locator("div[id]").filter(has_text="Publish assignment").last
        card.get_by_text("Add subtask", exact=True).click()
        dialog.get_by_label("Title", exact=True).fill("Prepare slides")
        dialog.get_by_text("Save task", exact=True).click()
        page.get_by_text("Prepare slides", exact=True).first.wait_for()
        page.locator("div[id]").filter(has_text="Prepare slides").last.get_by_text("Edit task", exact=True).click()
        dialog.get_by_label("Title", exact=True).fill("Prepare diagrams")
        dialog.get_by_text("Save task", exact=True).click()
        page.get_by_text("Prepare diagrams", exact=True).first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.keyboard.press("Control+k")
        page.get_by_label("Search terms").wait_for()
        page.keyboard.press("Escape")
        page.get_by_label("Search workspace").click()
        page.get_by_label("Search terms").fill("diagrams")
        dialog.get_by_role("link").first.click()
        page.wait_for_url("**/tasks?item=*")
        page.get_by_text("Prepare diagrams", exact=True).first.wait_for()
        # A cancelled session check during navigation should preserve the login.
        page.route("**/api/v1/auth/me", lambda route: route.abort(), times=1)
        with page.expect_event("requestfailed", predicate=lambda request: request.url.endswith("/auth/me")):
            page.goto(base + "/privacy")
        for route in ["/terms", "/privacy"]:
            page.goto(base+route)
            page.get_by_role("heading",level=1).wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.goto(base + "/help")
        page.get_by_label("Feedback",exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.get_by_label("Feedback", exact=True).fill("Synthetic beta check")
        page.get_by_text("Submit feedback",exact=True).click()
        page.get_by_text("Feedback saved",exact=False).wait_for()
        page.goto(base + "/settings?connections=1")
        page.get_by_text("Calendar and evidence sync").wait_for()
        page.goto(base + "/forgot-password?change=1")
        page.get_by_label("Current password").fill("ExamplePass123!")
        page.get_by_label("New password").fill("ChangedExample123!")
        page.get_by_text("Update password", exact=True).click()
        page.get_by_text("Password updated. Sign in again.").wait_for()
        assert not issues, issues
        print("Browser smoke passed")
    except Exception:
        print("At", page.url, issues, page.locator("body").inner_text()[:800])
        raise


def main():
    root = Path(__file__).resolve().parents[1]
    dist = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root.parent / "frontend/dist"
    sys.path.insert(0, str(root))
    os.chdir(root)
    with tempfile.TemporaryDirectory() as temp, socket.socket() as sock:
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///" + (Path(temp)/"browser.db").as_posix()
        os.environ["AI_PROVIDER"] = "mock"
        os.environ["STATIC_DIR"] = str(dist)
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
        command.upgrade(cfg, "head")
        from app.main import app
        from app.core.database import engine
        app.router.add_event_handler("shutdown", engine.dispose)

        sock.bind(("127.0.0.1", 0))
        base = "http://127.0.0.1:" + str(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        worker = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL","chrome"), headless=True)
                exercise(browser, base)
                browser.close()
        finally:
            server.should_exit = True
            worker.join(5)


if __name__ == "__main__":
    main()
