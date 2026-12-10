# Pathway

**Talk through your next semester.** Pathway is an independent academic advising prototype for IU Bloomington students. Its chat combines a student's saved course history with year- and program-specific bulletin passages. Students can refine a recommendation, review its checks, and explicitly apply a draft to their saved plan before verifying it in IU Stellic.

## Final project submission

| Required deliverable | Where to find it |
| --- | --- |
| Working software | This repository; [local setup](docs/LOCAL_DEMO.md) |
| Correctness validation | [Validation report and reproduction steps](docs/TESTING.md), [`tests/`](tests/), [GitHub Actions](https://github.com/nylonshah/advising-application/actions/workflows/tests.yml) |
| Interactive demonstration | [Download the standalone product tour](https://github.com/nylonshah/advising-application/raw/refs/heads/main/docs/pathway-demo.html), or open `/landing.html` on the running app |

The tour demonstrates Luddy, Kelley, and O'Neill recommendation → refinement → saving. **It is labeled as a scripted demonstration with synthetic records.** To demonstrate real model inference and persistence, follow the [live demo sequence](docs/LOCAL_DEMO.md#demo-sequence). GitHub displays HTML source; download `docs/pathway-demo.html` and open it in a browser to interact with it. It needs no server or model.

## Run the app

Requires Python 3.9+ with SQLite; the basic app has no third-party runtime dependencies:

```sh
python3 server.py --port 8006
```

Open http://127.0.0.1:8006. Explore the read-only sample workspace, or create an independent account. No email is sent; use a separate password of at least 12 characters. Select school → major → bulletin year in **Account**. Add courses in **My courses**. CSV and pasted course lists have a review step; PDF extraction is not implemented.

**Real chat also requires a running model.** After installing the model/runtime as described in [local setup](docs/LOCAL_DEMO.md), replace the command above with:

```sh
python3 scripts/run_local_demo.py --cpu --port 8006
```

This starts Qwen3-4B through llama.cpp and the app together. No API key is needed. CPU replies can take several minutes. Local accounts, conversations, and plans persist in the ignored `instance/advising.sqlite3`; they are separate from hosted accounts. Without a model, the app clearly labels its deterministic reference results as **not an AI reply**.

## What it does

- Chat with course-history context, relevant official bulletin passages, and tools for catalog, prerequisite, requirement, and instructor-history lookup.
- Refine a saved plan or the latest unsaved draft using course additions/removals that preserve everything else. See added, removed, and retained courses before applying.
- Review proposed changes before applying them. The server checks course codes, credits, known prerequisites, ownership, and record revisions; the model cannot silently save a plan.
- Keep course history editable, review partial degree/GenEd progress, and reopen or print saved plans.
- Import private, term-specific Registrar instructor grade distributions, with sample sizes and synthetic-data labels. [Details and limitations](docs/ENROLLMENT_PLUS_INTEGRATION.md). Rate My Professors is a manual link, not a data feed.
- Export account data or delete active records.

## Coverage and limits

The public corpus contains **234 documents / 966 passages** from the 2024–25, 2025–26, and 2026–27 bulletins. Kelley primary business majors and O'Neill programs have partial encoded rules. Selected Luddy CS/Data Science rules are encoded; additional Luddy profiles use retrieval-only advising. See [coverage](docs/PILOT_COVERAGE.md).

This is **not a certified degree audit**. Retrieval relevance and generated explanations can be wrong. Transfer awards, exceptions, GPA/residency policies, and unencoded requirements need review. Live offerings, seats, instructor assignments, and enrollment are not verified. Students make enrollment decisions in IU's official tools.

## Validate

```sh
python3 -m unittest discover -s tests -v
python3 scripts/seed_catalog.py
python3 scripts/export_landing.py
git diff --check
```

[GitHub Actions](https://github.com/nylonshah/advising-application/actions/workflows/tests.yml) runs tests on Python 3.12/3.13, verifies the reproducible seed and demo artifacts, checks both JavaScript files, and runs account/API journeys against a disposable PostgreSQL 17 database. Local runs skip PostgreSQL cases unless `TEST_DATABASE_URL` is configured. See the [validation report](docs/TESTING.md) for test scenarios, observed live model behavior, and limits of the evidence.

## Code and data

| Location | Responsibility |
| --- | --- |
| `advising/app.py`, `storage.py`, `postgres.py` | WSGI API, authentication, account-scoped persistence |
| `advising/chat_planner.py`, `retrieval.py` | Model tool loop, scoped bulletin retrieval, proposal validation |
| `advising/engine.py`, `pathways.py`, `gened.py` | Deterministic academic checks and course options |
| `advising/assistant.py`, `instructors.py`, `importers.py` | Reference fallback and reviewed imports |
| `static/` | Browser interface and product tour; no frontend build step |
| `data/`, `scripts/` | Public evidence, structured rules, source ingestion, demo tooling |

The data layers stay separate: source passages retain school/year/URL provenance; structured rules perform explicit checks; private student records live in the database. New downloaded prose never becomes executable degree rules automatically. [Source update instructions](docs/PILOT_COVERAGE.md#updating-sources).

For hosted operation see [Render setup](docs/HOSTING.md) and [model configuration](docs/CHAT_ADVISOR.md). Model weights, runtime binaries, student databases, and credentials are excluded from Git.

Independent student project; not affiliated with Indiana University.
