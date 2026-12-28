# Think2Act API Specification (`/api/v1`)

## Authentication (`/api/v1/auth`)
- `POST /register`: Create account, hashes password, returns user object and JWT bearer token.
- `POST /login`: Verify credentials and returns JWT bearer token.
- `GET /me`: Returns current user identity.
- `POST /logout`: Invalidates client session.

## Users (`/api/v1/users`)
- `GET /me`: Full profile details (bio, education, user_mode, timezone, career goal).
- `PATCH /me`: Update profile parameters.

## Dashboard (`/api/v1/dashboard`)
- `GET /`: Aggregate dashboard endpoint returning tasks summary, daily productivity score, active next action, today's tasks, active goals, and AI suggestion in a single unified round-trip.

## Goals (`/api/v1/goals`)
- `GET /`: List user goals.
- `POST /`: Create goal.
- `GET /{id}`: Fetch goal by ID.
- `PATCH /{id}`: Update goal.
- `DELETE /{id}`: Delete goal.

## Tasks (`/api/v1/tasks`)
- `GET /`: List tasks with query filters (`status`, `priority`, `goal_id`, `category`).
- `POST /`: Create task.
- `GET /{id}`: Get task details.
- `PATCH /{id}`: Update task.
- `POST /{id}/complete`: Mark task completed and record UTC timestamp.
- `DELETE /{id}`: Delete task.


## Execution endpoints under `/api/v1`

- `POST /onboarding` saves the user's goal, availability, target role, optional self-reported skills and reminder preference.
- `POST /thoughts` takes `text` and 1–30 reviewed `tasks`. Each task may have a goal, skill IDs, priority, estimate and due time. The batch and history entry commit together.
- `GET /reminders` lists upcoming, overdue and missed work for the current account.
- `GET /users/activity` supports `event_type`, `offset` and `limit`.
- `PUT /settings/availability` accepts work times in HH:MM format, preferred sprint minutes and an optional `execution_reminders` flag.
- `POST /planner/auto-schedule?schedule_date=2030-01-15` previews the selected workday. `POST /planner/confirm` accepts the returned suggestions as `confirmed_slots`.
- `GET /focus/active` returns the running session or null. `POST /focus/sessions/{id}/finish` saves durations and optionally completes the linked task.
- `GET /progress/productivity?days=30` returns daily scores, focus totals, estimation accuracy and peak focus time.


## Coach and skills under `/api/v1`

- `GET /ai/usage` reports the configured mode, last response mode, daily request limit and token usage when available.
- `POST /ai/breakdown` accepts a message and returns editable drafts. Submit approved drafts through `POST /thoughts`.
- `POST /ai/chat` accepts a message and optional conversation ID. Resolve each pending action once with `POST /ai/actions/{id}/confirm` or `POST /ai/actions/{id}/reject`.
- `GET /roles` and `GET /skills/gaps?role_id=...` return role benchmarks, weighted gaps and confidence. With no role ID the profile target is matched first. The default benchmark is backend software engineering.
- `POST /learning/paths/generate` accepts optional role and goal IDs. Convert a milestone with `POST /learning/items/{id}/convert-to-task`. Completing the task or calling `POST /learning/items/{id}/complete` updates the same work and evidence.
- `POST /imports/preview` accepts platform and handle. GitHub uses up to 50 recently pushed public repositories. Codeforces examines the last 100 submissions. For LeetCode supply handle `self` and newline-separated public problem URLs in `links`. To import, repeat the body with the selected keys in `selected` at `POST /imports/apply`. Remote results are checked again before saving.
