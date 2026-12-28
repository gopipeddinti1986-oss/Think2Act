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

## Career tools

- **Jobs** accepts pasted descriptions or public Greenhouse board tokens. Review the first 100 results before saving a private listing. Matching averages capped skill-level ratios against the target you set. A missing catalog skill counts as zero. Track stages, notes and follow-up dates in the app. No application is sent.
- **Résumé** extracts text from a text PDF (12 pages maximum) or DOCX up to 3 MB. Check the text and edit it before saving. The parser does not retain the uploaded file. Saved text, sections and feedback stay in your account. Choose a listing or role, revise and compare saved versions, then download text. Marking advice reviewed never adds claims or increases scores. The checklist is a local heuristic.
- **Interviews** provides technical, behavioral and system design practice with three difficulty levels, a follow-up and a report. The local rubric uses term overlap, detail and reasoning cues. Treat results as practice signals. Qualifying skill answers feed the evidence history.
- **Decisions** compares two practice schedules using skill gaps, converts a path to a goal and learning plan, and lets you rate options with weighted criteria. Weekly estimates reflect the displayed assumptions.
- **Settings** includes password changes, account export and permanent deletion. Forgotten passwords require the mail settings in the [release guide](docs/release.md). Password changes and server logout invalidate previous sessions.

Existing example records are preserved on upgrade. Global sample postings are hidden from new searches. Historical résumé drafts may contain example text from earlier versions. Check any old draft before reusing it.

## Release preparation

Revision 014 adds posting ownership, follow-up dates and account recovery. Run migrations before updating the service. See [release checks, backup and rollback](docs/release.md). The verification workflow does not publish or deploy the app.

 The default coach is rule-based. The readiness benchmark uses the built-in role catalog.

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

## Phase 7 workflow

Use Tasks to edit a deadline, goal, skills, priority or duration. Subtasks and prerequisites must finish before the parent or dependent task can complete. Deleting a prerequisite releases its links. Repeating tasks produce one new occurrence per completion using the prior deadline in the profile time zone. Monthly repeats clamp to the last day of a shorter month. Goal milestones are linked tasks.

Drag planner blocks onto hourly targets or choose a precise time and date. The last 50 missed blocks can be moved without duplicating them. Decisions supports weighted criteria, tied recommendations, review dates and outcome notes. Use Ctrl/Cmd+K to search your workspace. Upgrade to migration 015 before starting the app.

## Coaching and integrations

Run migrations through 018_career. Use AI Coach > Weekly review to see the last seven days, manage optional memory, restrict proposals and set the planner budget. Remote feedback is opt-in per interview answer and uses the configured coach. Scores are local practice heuristics. Estimates use provider-reported token totals and an optional blended cost rate.

Settings > Connected Accounts can authorize Google or Microsoft calendar availability and public GitHub evidence. Calendar synchronization is one-way and stores busy periods for the next 14 days. It does not edit the external calendar. A separate Google sign-in is available for new accounts after provider setup. Existing password identities are never merged automatically. Set up the optional worker as described in docs/release.md for scheduled notifications, hourly sync and daily Greenhouse discovery. Keep one scheduler active.

Job preferences let you discover and privately save up to 25 matching listings at a time across four Greenhouse boards. Preference keywords use substring matching. The skills summary reflects saved listings only. Use the job card to start targeted interview practice and add tasks for missing skills. Resume versions show supporting work and offer TXT, DOCX and browser print/PDF export. Scenario projections are adjustable planning assumptions.

## Beta experience

Signed-out visitors can start the tour at / or /welcome. Signed-in users open /help for guidance and feedback. Feedback is stored in their activity history and available for export or deletion. Run python -m app.metrics from backend to read aggregate event counts and distinct account counts over 28 days. The report excludes task contents, email addresses and feedback text.

Privacy and terms pages are draft product descriptions for review. Before public use, identify the responsible operator, publish support and privacy contacts, specify retention windows and approve the documents for the intended audience. No automatic deployment is configured.
