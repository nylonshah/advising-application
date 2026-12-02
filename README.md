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

- IUB **B.S. Computer Science · Data Science specialization**, **2024–2025** and **2026–2027** bulletin versions.
- CS core, specialization and selected mathematical-science requirement slots, with grade checks, honors normalization and allocation rules preventing restricted reuse.
- CSV/plain-text import with confirmation, manual editing and explicit handling of missing grades, external credits and in-progress courses.
- Ranked course combinations, exclusions, interests, saved snapshots, source links, a bulletin library, independent student accounts, record export/deletion and feedback.
- Requirement questions work in source-backed mode without AI. With optional AI configured, a student can consent to an explanation grounded in the checked result.

This is a **partial planning tool**. GenEd, school requirements, aggregate credit rules, GPA, residence and individual exceptions are visibly unresolved. Target-term offerings, seats and meeting times are not seeded. It cannot certify graduation or enroll students. Other IUB schools have reference links, not automated advising support.

## Course imports

Paste one course per line:

```text
CSCI-C 200, A, 4, Fall 2024
CSCI-C 212, A-, 4, Spring 2025
CSCI-C 343, IP, 4, Fall 2026
```

Or upload CSV with `code,grade,credits,status,term,origin` columns; see [example courses](data/example_courses.csv). A missing grade remains unknown. The preview never saves history until the student confirms and saves it. Completed IU courses with missing final grades pause plan generation and appear in a correction notice; enter actual grades or correct the status to in progress. Saving a course list does not imply its requirements have been verified.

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

## Optional AI

Set `OPENAI_API_KEY` and `OPENAI_MODEL` in the server environment to enable consented explanations through the OpenAI Responses API. A `.env.example` lists configuration; the application does not automatically load `.env` files. The model receives a limited academic summary and selected source summaries, with no account name/email and `store: false`. Configure provider retention settings deliberately. The deterministic checker remains authoritative and works if AI fails.

## Hosting for a small invited pilot

The included `wsgiref` server is for **local development**. Before hosting, use a production WSGI server behind HTTPS and a private persistent SQLite volume. For example, after installing a current supported Gunicorn version:

```sh
gunicorn 'advising.app:Application()' --bind 0.0.0.0:8000 --workers 1 --threads 4
```

Set `APP_ORIGIN=https://your-domain.example`, `COOKIE_SECURE=1`, `INVITE_CODE`, and `ADVISING_DB` to a private persistent path. Use one application instance. No cloud resources have been provisioned or paid plans purchased by this build. Review the deployment boundaries in the build requirements before inviting real users.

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
