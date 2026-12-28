# Think2Act release guide

## Before any public release

The root Dockerfile builds one service for the web app and API. The development Compose file stays separate. GitHub Actions checks the build, tests, loopback browser journey, disposable PostgreSQL migration and backup restore. Check the run for the exact release commit. No image goes to a registry and there is no deployment job.

1. Build with `docker build -t think2act:review .`. Keep the previous verified image and record both commit IDs.
2. Provision an isolated staging database and an HTTPS origin only when authorized. Use a secret manager to inject the following values at runtime. Never commit a populated environment file or put mail, database or AI credentials in frontend variables.
3. Use the release image to run `python -m alembic upgrade head` once with the intended database settings. Confirm `python -m alembic current` shows `018_career`. Run the image with its default command. The default port is 8000. If changing PORT, configure the platform probe and override the image health check. Configure HTTPS at the proxy, request size limits of 3.1 MB, rate limits for auth, board searches and uploads, timeouts, and CPU and memory limits for document processing.
4. Test with synthetic accounts. Confirm database readiness, deep links, private listings, role plans, export, deletion, delivery to a test mailbox, single-use links and sign-out. Confirm a public board with authorized test data. Run the beta checklist and record approval before directing any traffic to the service.

| Variable | Value |
| --- | --- |
| ENVIRONMENT | production (image default) |
| APP_ORIGIN | HTTPS origin without a trailing slash |
| DATABASE_URL | postgresql+asyncpg URL with encoded credentials and trusted TLS certificate |
| JWT_SECRET | Independently generated, high entropy and at least 32 characters |
| SMTP_HOST, SMTP_PORT | STARTTLS host and port, default 587 |
| SMTP_FROM, SMTP_USER, SMTP_PASSWORD | Verified sender and mail service credentials |
| AI_PROVIDER | mock until explicitly configured and verified |
| STATIC_DIR | /srv/public (image default) |

## Operations

Probe `/health/live` for process health and `/health/ready` for database access and the session migration. Watch 5xx responses and request duration at the proxy. Slow requests over one second and failed responses of 500 or above are logged by route template. Avoid collecting bodies, tokens, query strings or résumé text. Alert on three consecutive failed readiness probes, sustained elevated errors, mail failures and missed backups. Confirm the alert reaches the operator in staging.

The Chrome smoke test includes 60 local reads across readiness, account and listings at concurrency four. Its three-second p95 threshold detects major regressions. Run a representative staging workload and agree on capacity and latency limits before opening access.

### Backup and rollback

Use PostgreSQL client tools compatible with the server. Supply PGHOST, PGPORT, PGUSER, PGDATABASE, PGSSLMODE=verify-full and a restricted PGPASSFILE. Schedule `sh ops/backup.sh /encrypted/backups` daily and before each migration. Copy successful archives to access-controlled, encrypted off-site storage. Define retention and deletion handling before collecting personal data.

Run `sh ops/verify-restore.sh /path/to/trusted.dump` on an isolated test cluster after changing the connection settings. The script creates a temporary database, restores the archive, queries the revision and account and application counts, then drops only its temporary database. Compare with the source snapshot and log restore duration. Test recovery regularly. Role grants and cluster secrets are managed separately.

If readiness or smoke checks fail, stop traffic and pause writes. Roll back the image only if the schema remains compatible. Otherwise restore a verified pre-release backup to a new database and reconcile later writes before switching connections. Avoid downgrading 014 against live data because its downgrade removes private posting ownership and recovery fields.

## Beta acceptance record

Use consenting testers and fictional details in an approved staging environment. Record build, browser, viewport, task, expected and actual result, accessibility barriers and severity. Avoid recording personal data.

- Complete setup, turn a thought into tasks, schedule and finish a focus session. Confirm evidence and history.
- Navigate with keyboard only, check visible focus and form names with a screen reader, test zoom at 200% and use a narrow phone. Check error messages, small screens and touch controls.
- Import a listing, track an application, revise a résumé, practice an interview, compare roles and create a goal. Ask users to explain how the scores were derived.
- Reset a password, try the old link, export data and delete the test account. Verify another test account is unaffected.
- Triage feedback, retest fixes and record the release decision. Keep public launch disabled until separately authorized.

## Private staging and production preparation

Use separate Compose projects, databases, key sets, mailboxes and storage for staging and production. No workflow starts the release stack. The release operator should provide these values from protected host configuration outside the checkout.

- Set STAGE, DOMAIN (hostname only), RELEASE_IMAGE (immutable digest), TLS_DIR (managed fullchain.pem and privkey.pem), RUNTIME_ENV, BACKUP_ENV, BACKUP_DIR and PG_CA. BIND_IP defaults to loopback. Keep that default during preparation. Set HTTPS_PORT only for a private port mapping with a matching upstream proxy.
- RUNTIME_ENV contains the service variables above. Set CONNECTION_KEY to an independent Fernet key if connections are enabled. Back it up separately. Set GOOGLE, GITHUB and MICROSOFT client IDs and secrets using the respective _CLIENT_ID and _CLIENT_SECRET suffixes. Register the exact HTTPS APP_ORIGIN followed by /connect. Google login creates a separate provider identity and never merges existing password accounts by email. Calendar imports read only free/busy periods. GitHub imports public repositories by verified handle. Disconnect locally and revoke the grant at the provider to terminate external access.
- Set VAPID_PRIVATE_KEY, VAPID_PUBLIC_KEY and VAPID_SUBJECT for push. Supply AI_USD_PER_MILLION_TOKENS only for a blended estimate. Actual billing may differ. Use mock AI and an isolated mail sink during staging tests.
- BACKUP_ENV is an isolated PostgreSQL client environment. Grant the backup principal read-only access, supply its credentials through private runtime configuration, use a compatible client version and an encrypted backup volume. Mirror to protected off-site storage according to the chosen retention policy.
- Verify configuration with docker compose -f ops/compose.release.yml config --quiet. Before an authorized rollout, take and verify a separate pre-migration backup, run the migration service, then start the stack and confirm health. Use one scheduler replica. Its ten-minute cycle handles reminders, hourly sync and daily discovery only for opted-in accounts.
- Schedule ops/monitor.py every minute with the same host environment and an optional approved HTTPS ALERT_WEBHOOK. Monitor exit codes independently, route slow response logs and delivery errors to the operator, test missed backup alerts, monitor certificate renewal, and reload nginx after certificate or API container changes. Keep the last known good image digest and pre-migration database snapshot available.
- GitHub runs a disposable workload with four concurrent clients, registrations, milestone completion, account isolation and deletion. It verifies the Compose and proxy configuration, starts a disposable API and PostgreSQL and tests restore. It cannot validate production DNS, provider access, alert routing or real-data scale.

## Beta release gates

Keep staging access limited to approved testers. The public pages at /privacy and /terms are drafts. Resolve operator identity, contact details, retention, supported regions and review requirements before any public launch. The current automated checks use synthetic users. They do not establish production readiness on their own.

Record the exact commit, test date, owner and outcome for each gate. A blank gate remains open.

| Gate | Evidence required |
| --- | --- |
| Build and persistence | Successful CI, staging upgrade from a snapshot and isolated restoration |
| Identity | Real test mailbox reset and expiry, authorized Google sign-in, disconnect and revoked consent |
| Data boundaries | Confirm cross-account separation and export/delete handling for the configured providers |
| Sync | Verify busy times across a timezone change, evidence deduplication and notification opt-out |
| Career | Check title filters against an authorized board, validate exports and review coach quality |
| Accessibility | Keyboard, focus order, contrast, screen reader, phone layout and zoom |
| Feedback | Collect consented usability observations, resolve critical issues and record a retest |
| Operations | Confirm TLS, backups, alert delivery and rollback on the approved hosting environment |
| Release | Record operator approval and explicit public launch authorization |

To review the beta, use the 28-day aggregate report in app.metrics. Compare onboarding, task completion, focus completion and feedback counts. These are event counts and unique account counts, not conversion rates. Keep raw feedback restricted to authorized operators.
