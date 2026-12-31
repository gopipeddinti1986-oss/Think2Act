# Think2Act integrations

Use only free accounts without paid upgrades or automatic top-ups. Save the following in [Vercel Production](https://vercel.com/gopi24/think2-act/settings/environment-variables). Mark passwords, client secrets and API keys sensitive. Never commit credentials or put them in chat. Redeploy main to load changes. Enable one provider at a time and verify with a test account.

## 1. Browser notifications and scheduled updates

In [Connected Accounts](https://think2-act.vercel.app/settings?connections=1), save the updates you want, enable push and grant browser permission. The first notification is local. Verify an actual scheduled delivery separately. One subscription is stored per account. Keep the existing VAPID keys and CONNECTION_KEY stable. Replacing the latter makes saved links unreadable.

The public repository's [scheduled workflow](https://github.com/gopipeddinti1986-oss/Think2Act/actions/workflows/reminders.yml) requests a short-lived GitHub identity token. It runs roughly every ten minutes. Schedules can be delayed or disabled after inactivity. Check Actions for successful runs. Disable the workflow to pause processing. Do not run a second scheduler alongside it.

## 2. AI coaching

Create a [Groq Free key](https://console.groq.com/keys) for a dedicated free organization. Set AI_API_KEY. The deployed AI_PROVIDER is groq and AI_MODEL is openai/gpt-oss-20b. Check [free limits](https://console.groq.com/docs/rate-limits). Test with a synthetic prompt and inspect the coach's last response mode because provider errors can fall back to local coaching. Use local only for private material.

## 3. Password reset and email reminders

Use [Brevo Free](https://app.brevo.com/settings/keys/smtp). Set SMTP_USER to the SMTP login, SMTP_PASSWORD to a generated SMTP key, SMTP_FROM to a verified sender address. Vercel defaults to smtp-relay.brevo.com on port 587 with STARTTLS when all three are present. Check a reset email and link using a mailbox you control. A successful request alone does not prove delivery.

## 4–6. OAuth connections

Set the web callback exactly to `https://think2-act.vercel.app/connect` and the homepage to `https://think2-act.vercel.app`. Register applications under your own accounts.

- [Google](https://console.cloud.google.com/auth/clients) — enable Calendar API and create a Web application OAuth client. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET. Add test users during testing. Test Google sign-in with a new email, then separately connect Calendar and sync busy periods. Public calendar access may require Google review.
- [GitHub](https://github.com/settings/applications/new) — create an OAuth App. Set GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET. Connect and check the public repository import. No personal access token is needed.
- [Microsoft Entra](https://entra.microsoft.com/) — register a Web app for organizational and personal Microsoft accounts. Use delegated Calendars.ReadBasic and offline_access. Set MICROSOFT_CLIENT_ID to the application ID and MICROSOFT_CLIENT_SECRET to the secret value. Test calendar sync. Use an existing eligible directory and skip setup if payment is required.

The public /api/v1/connections/providers endpoint reports configured options. It does not validate provider credentials or prove delivery.
