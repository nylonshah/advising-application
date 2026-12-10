# Pathway — academic advising MVP

A source-backed course-planning workspace for IU Bloomington students. Students create an independent account, enter their courses, review progress, compare draft semester plans, ask requirement questions, and save/export their records.

## Run locally

Requires Python 3.9+ with SQLite. No packages or API keys are needed for the core application.

```sh
python3 server.py
```

Open **http://127.0.0.1:8000**. Choose **Explore an example workspace** for a read-only synthetic example, or create an account to use your own courses. No IU credentials are requested, and no verification email is sent. Use an independent password of at least 12 characters. Local records are in the ignored `instance/` directory.

```sh
python3 -m unittest discover -s tests -v
```

## What is supported

- Kelley: all 12 primary B.S. Business majors in the 2024–25, 2025–26 and 2026–27 bulletins; optional year-matched co-majors.
- O’Neill: all eight B.S. Public Affairs majors plus Arts Management, Healthcare Management and Policy, Environmental Science, and Environmental and Sustainability Studies in those three cohorts.
- Luddy CS / Data Science: the existing reviewed 2024–25 and 2026–27 pathways.
- Shared GenEd Progress: English composition, math modeling, A&H, S&H, natural sciences, world languages/cultures and Bloomington residence; historical approval evidence depends on the taken term.
- Independent student accounts, course import/editing, source links, draft planning, saved snapshots, questions, export and feedback.

This remains a **partial audit**. The degree dropdown is a program index, not certification of complete policy coverage. GPA, permissions, topic-specific courses, substitutions, joint-degree breadth and concentrations remain review items. Kelley joint BIDS/Music Business degrees, double-primary-major audits, minors and future bulletins are outside the automated pilot. No seats or meeting times are verified. See [coverage](docs/PILOT_COVERAGE.md).

## Course imports

Paste one course per line:

```text
CSCI-C 200, A, 4, Fall 2024
CSCI-C 212, A-, 4, Spring 2025
CSCI-C 343, IP, 4, Fall 2026
```

Or upload CSV with `code,grade,credits,status,term,origin` columns; see [example courses](data/example_courses.csv). A missing grade remains unknown. The preview never saves history until the student confirms and saves it. Completed IU courses with missing final grades pause plan generation and appear in a correction notice; enter actual grades, use the explicit minimum-grade confirmation dialog, or correct the status to in progress. Confirmations preserve blank grades and produce provisional progress. Saving a course list does not imply its requirements have been verified.

## Bulletin storage

The [IUB bulletin directory](https://bulletins.iu.edu/iub/index.html) links school/year editions on multiple official hosts. The app keeps **source evidence**, **program/year-scoped retrieval summaries**, and **structured executable rules** separate. `data/catalog.json` contains the reviewed seed; `scripts/seed_catalog.py` deterministically builds it. New downloads are staged for review and never become live rules automatically.

```sh
python3 scripts/sync_bulletins.py discover
python3 scripts/sync_bulletins.py stage \
  --url https://bulletins.iu.edu/iub/sice/2024-2025/undergraduate/degree-programs/bs-computer-science/data-science.shtml \
  --year 2024-2025 --school Luddy --program-id iub-cs-ds-2024-2025
```

Both commands also accept `--html /path/to/saved-official-page.html` for offline work. Staged files need human review and explicit rule authoring. The app does not assume one parser works for every school.

To add reviewed term offerings, normalize a CSV to `code,status` (`listed` or `not_listed`) and use:

```sh
python3 scripts/import_offerings.py /path/to/reviewed-offerings.csv \
  --term 'Spring 2027' \
  --source-url https://registrar.indiana.edu/calendars/schedule-of-classes.html
```

This is an owner-operated import of a reviewed list, not an automatic parser for every Registrar spreadsheet. Without it, offering status stays unknown. It never represents live seat availability.

## Conversational AI planning

Ask Pathway is the primary workspace. Students ask questions, compare courses,
review proposed plan/preferences changes, then Apply to save. Course history and
profile pages supply editable context. My plan links to IU Stellic for official
verification and self-service enrollment.

Synthetic testing uses Gemini's quota-limited free API with local planning tools. Do not submit real student records to the unpaid service.
Set `GEMINI_API_KEY` directly in Render; optional `GEMINI_MODEL` defaults to
`gemini-3.1-flash-lite`. Student consent is required before academic context is sent.
The model prepares changes; application code validates them and the student applies
them. Outages/quota exhaustion fall back to source-backed answers without writes.
See [chat advisor setup and boundaries](docs/CHAT_ADVISOR.md).

## Hosting for a small invited pilot

[Render setup](docs/HOSTING.md) uses a free web service and a separate free PostgreSQL database. SQLite remains the dependency-free local option. Render's free filesystem is ephemeral; the app refuses to start there without `DATABASE_URL`. Free Render PostgreSQL expires after **30 days**: export/migrate or upgrade before expiry. Free services sleep when idle, so first load may be slow.

```sh
pip install -r requirements.txt
gunicorn wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 4
```

Set `DATABASE_URL`, `COOKIE_SECURE=1`, and `INVITE_CODE` in hosting settings. Never upload a local student database or commit credentials. Optional AI is off until its environment variables are configured.

## Project map

- `advising/engine.py`: deterministic academic checks and planner.
- `advising/assistant.py`: scoped retrieval, checked answers and optional explanation.
- `advising/app.py`, `storage.py`: API, sessions, SQLite and student isolation.
- `static/`: responsive browser UI, with no frontend build step.
- `data/`, `scripts/`: reviewed facts, imports and staging workflows.
- `tests/`: academic regression cases and in-process WSGI journeys.
- [Build requirements and data architecture](docs/BUILD_REQUIREMENTS.md)
- [Validation and manual testing](docs/TESTING.md)
- [Roadmap for GenEd, Kelley, O'Neill and broader IUB coverage](docs/IUB_EXPANSION_PLAN.md)
- [Longer-term development plan](DEVELOPMENT_PLAN.md)

Independent prototype; not affiliated with Indiana University.

## Local chat demo

See [docs/LOCAL_DEMO.md](docs/LOCAL_DEMO.md). Run `python3 scripts/run_local_demo.py --port 8006` (or add `--cpu` when Metal is unavailable). This uses the persistent local SQLite database, not Render's PostgreSQL database. No model API key is required.

## Product landing page

Open `/landing.html` on the running server for a presentation page and a scripted three-step product tour. Luddy, Kelley and O'Neill examples show recommendation, refinement and sample saving. These interactions do not call a model or modify student accounts. The page links to the working application.

For a single-file offline copy, run `python3 scripts/export_landing.py` and open `docs/pathway-demo.html`.

## Instructor evidence

My courses → Professor & grading history imports IU Registrar grade-distribution CSVs downloaded through the student's own IU login. The advisor can compare historical course/instructor outcomes for an exact term, with sample sizes and sources. This is separate from transcript imports. It does not fetch RMP ratings or verify future teaching assignments. See [integration notes](docs/ENROLLMENT_PLUS_INTEGRATION.md). A clearly marked synthetic example is included for testing.
