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
        page.goto(base + "/register")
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
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
        command.upgrade(cfg, "head")
        from app.main import app
        from app.core.database import engine
        app.router.add_event_handler("shutdown", engine.dispose)
        app.mount("/assets", StaticFiles(directory=dist / "assets"))

        @app.get("/{path:path}")
        def index(path: str):
            return FileResponse(dist / "index.html")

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
