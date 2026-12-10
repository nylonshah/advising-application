# Render pilot

## Existing pilot configuration (recorded December 3, 2026)

- URL: https://pathway-djt7.onrender.com
- Service: existing Render Pathway service, Ohio, Free.
- Source branch: `codex/iub-school-pilot` (PR #3).
- Database: separate Free PostgreSQL 18 instance; public inbound traffic blocked.
- Expiry displayed by Render: **January 2, 2027**. Migrate/export or upgrade before expiry.
- Secrets: configured in Render environment settings; never copied into this repository.
- Verified in the hosted browser: invited signup, course import/save, 4 of 7 expected GenEd groups for the synthetic record, Kelley and O’Neill planning, saved-plan persistence after reload, sign-out/sign-in persistence, and continued operation with database public access blocked. No inspected console warnings/errors.
- Existing local student records were not uploaded. A separate synthetic hosted test account was used.

`render.yaml` defines a $0 web service and a separate $0 PostgreSQL database, with database access restricted to Render's internal network. Render's free PostgreSQL expires after 30 days. Before expiry, export/migrate or upgrade; this is a temporary testing tier. Web services sleep after inactivity and may take about a minute to wake.

1. Sign into Render using GitHub. Connect only `nylonshah/advising-application`.
2. Create a Blueprint from branch `codex/iub-school-pilot` and review `render.yaml`.
3. Choose a private `INVITE_CODE` for friends. The database URL is wired by the Blueprint. Do not paste credentials into chat or commit them.
4. Confirm the displayed $0 resources and deploy. If an existing web service was created manually, point it at this branch, use `pip install -r requirements.txt`, start with `gunicorn wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 90`, set `COOKIE_SECURE=1`, and connect `DATABASE_URL` to the database's internal connection string.
5. Verify account creation, saving/reloading history, GenEd Progress, draft generation and plan saving at the HTTPS URL.

The local SQLite file is not uploaded. Hosted users create their own accounts. No model key is needed for deterministic checks. Hosted AI requires the optional Gemini setup in CHAT_ADVISOR.md. The local Qwen model is not bundled into Render.

## Operational limits

Add password recovery/email verification and operator backup/restore procedures before a broader launch. School policy coverage is partial; see PILOT_COVERAGE.md. Database credentials must stay in Render secrets. No paid plan is authorized by this configuration.

The submission version is on `main`. Updating `main` does not switch this existing service from its configured pilot branch. Use the local setup for the verified Qwen chat demonstration.
