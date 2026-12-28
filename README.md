# Think2Act

Think2Act is a personal productivity + career-intelligence system built around one core loop:

```
GOAL → TASK → PLAN → FOCUS → COMPLETE → PROGRESS → EVIDENCE → SKILL → SKILL GAP → LEARNING → BETTER SKILL → BETTER JOB MATCH → APPLICATION → INTERVIEW → OUTCOME
```

## Core workflow

1. Register and complete Setup to choose a goal, target role, working hours, time zone, focus duration and optional self-reported skills. Existing users can open `/onboarding`.
2. Open **Thought**. Separate actions with commas or new lines. Review titles, priorities, deadlines, estimates, goals and skills. Local rules suggest drafts. Approval saves the thought and its tasks together.
3. Use **Planner** to choose a day and schedule a task or review the proposed plan. Proposals use profile work hours, task priority and free time. Overlapping blocks are rejected. Dates and times in browser controls use the device time zone.
4. Use **Focus** from a task or schedule block. The server keeps the active session. The browser stores distraction intervals by session so a refresh on the same browser restores them.
5. Follow completed work in **History**, **Progress** and **Skills**. History includes approved thought text. Completion through the task button, status update, Focus or a confirmed coach action uses the same evidence and activity logic.

### Reminders and scoring

The bell shows upcoming deadlines and scheduled blocks within 15 minutes, overdue tasks and recently missed blocks. Reminders refresh every 30 seconds in the open app. Dismissal is local to the browser. Settings saves execution reminders, work hours and sprint length. There is no background email or push delivery.

Daily analytics follow the profile time zone. A session counts on the day it finishes. The daily score gives up to 50 points each for task completion and productive time as a fraction of tracked time. Missing inputs contribute zero. Daily tasks include completions, scheduled or due work and new undated tasks. Manually reported minutes count only for completed tasks without timer history. Prior saved snapshots are preserved.

Job listings, resume scoring, interview practice and the initial decision example include demonstration data. The default coach is rule-based. The readiness benchmark uses the built-in role catalog.

## Verification

From `backend`, install `requirements.txt` and run `python -m pytest -q`. Tests use isolated SQLite databases. From `frontend`, run `npm ci` and `npm run build`. For the optional browser smoke test, build with `VITE_API_URL=/api/v1`, install Python Playwright and Chrome, then run `python tests/browser_smoke.py` from `backend`. The test serves the build on loopback and migrates a temporary database.

## Quick Start (Docker Compose)

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- Interactive OpenAPI Docs: http://localhost:8000/docs
