# Render pilot

`render.yaml` defines a $0 web service and a separate $0 PostgreSQL database, with database access restricted to Render's internal network. Render's free PostgreSQL expires after 30 days. Before expiry, export/migrate or upgrade; this is a temporary testing tier. Web services sleep after inactivity and may take about a minute to wake.

1. Sign into Render using GitHub. Connect only `nylonshah/advising-application`.
2. Create a Blueprint from branch `codex/iub-school-pilot` and review `render.yaml`.
3. Choose a private `INVITE_CODE` for friends. The database URL is wired by the Blueprint. Do not paste credentials into chat or commit them.
4. Confirm the displayed $0 resources and deploy. If an existing web service was created manually, point it at this branch, use `pip install -r requirements.txt`, start with `gunicorn wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 90`, set `COOKIE_SECURE=1`, and connect `DATABASE_URL` to the database's internal connection string.
5. Verify account creation, saving/reloading history, GenEd Progress, draft generation and plan saving at the HTTPS URL.

The local SQLite file is not uploaded. Hosted users create their own accounts. OpenAI credentials are optional; no key is needed for academic checks or source-backed questions.

## Operational limits

Add password recovery/email verification and operator backup/restore procedures before a broader launch. School policy coverage is partial; see PILOT_COVERAGE.md. Database credentials must stay in Render secrets. No paid plan is authorized by this configuration.
