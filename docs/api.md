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
