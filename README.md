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

## Coach and learning

After upgrading an existing checkout, run `alembic upgrade head` from `backend` against the intended database before starting the API. Revision 013 adds an optional task link to each milestone. Existing milestones are preserved without guessing links to previous tasks.

- **Thought** offers local generation and an optional coach breakdown. Review drafts before saving. The coach can also propose creating, scheduling and completing tasks. Each chat proposal needs an explicit decision.
- **AI Coach** uses local rules by default. For remote inference set `AI_PROVIDER` to `openai`, `groq` or `gemini`, set `AI_MODEL` to a supported tool-calling model, and set `AI_API_KEY` in the server environment. Restart the backend. Keep credentials out of browser configuration and source control.
- Remote requests include the prompt, recent conversation, task and goal titles, work hours, progress and skill gaps. Use local mode for private material. The UI reports provider mode, fallback, daily requests and provider-reported tokens. `AI_DAILY_LIMIT` defaults to 50 requests per user and profile day. This limits requests, not currency spend.
- **Learning** compares skills against nine built-in role benchmarks. Select a target, link a goal and generate practice tasks. Readiness is the importance-weighted percentage of target points reached, capped per skill. Experience and confidence influence which drills appear. New evidence updates the comparison. Generate a fresh plan to adapt remaining work without rewriting a previous plan.
- **Skills** supports opt-in previews of original public GitHub repositories and accepted Codeforces submissions, plus manually supplied LeetCode problem links. Import only your own work. No private account tokens are needed. Repeated imports skip the same source ID. Public handles do not verify ownership. Language and practice estimates are approximate. Repeated evidence of the same type receives diminishing weight.

## Verification

From `backend`, install `requirements.txt` and run `python -m pytest -q`. Tests use isolated SQLite databases. From `frontend`, run `npm ci` and `npm run build`. For the optional browser smoke test, build with `VITE_API_URL=/api/v1`, install Python Playwright and Chrome, then run `python tests/browser_smoke.py` from `backend`. The test serves the build on loopback and migrates a temporary database.

## Quick Start (Docker Compose)

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- Interactive OpenAPI Docs: http://localhost:8000/docs
