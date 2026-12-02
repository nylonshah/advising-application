# MVP build requirements and implementation map

## What must exist

| Requirement | Implemented in | Current boundary |
| --- | --- | --- |
| Student accounts and isolated records | `advising/storage.py`, `advising/app.py` | Independent email/password accounts; no email verification/reset yet |
| Course entry and reviewed imports | `advising/importers.py`, `static/app.js` | CSV/plain text; no transcript PDF/OCR |
| Degree and bulletin selection | `data/catalog.json` | IUB CS · Data Science, 2024–25 and 2026–27 |
| Academic evaluation | `advising/engine.py` | Core, specialization and selected math slots; partial audit |
| Semester planning | `advising/engine.py` | Prerequisite-checked course combinations; offering data initially unknown |
| Requirement questions | `advising/assistant.py` | Scoped retrieval and checked answers; optional consented OpenAI explanation |
| Persistent plans and conversation | SQLite | Plans retain inputs, revisions, rule version and date of source review |
| Student interface | `static/` | Overview, history, planner, questions, bulletin library, saved plans, profile |
| Verification | `tests/`, GitHub Actions | Academic rules and WSGI request flows, including cross-account isolation |

## Local dependencies

Python 3.9+ with SQLite is sufficient. There is no Node build or runtime dependency. Start with `python3 server.py` and open `http://127.0.0.1:8000`.

This MVP deliberately replaces the proposed Next.js/Supabase stack with one Python WSGI application, SQLite, and plain browser JavaScript. The repository was empty and the available local runtime had Python but no Node. Keeping the first implementation dependency-free also makes local iteration and deterministic testing straightforward. SQLite is suitable for a small single-instance pilot, not a multi-instance deployment with ephemeral disks.

## Storage design for IUB bulletins

The root bulletin page is an edition directory, not one uniform document. It links school/year bulletins across multiple hosts; the College and Kelley use different page structures from Luddy. General Education is separately published. Keep three layers:

1. **Source evidence:** original URL, school, campus, year, retrieval date, heading and page content hash. Downloaded HTML and extracted draft passages belong in `data/staging/` for human review; this directory is ignored by Git and never loaded by the application.
2. **Searchable summaries:** program-scoped chunks, carrying program ID, year, source ID and review state. The pilot ships short editorial summaries in `data/catalog.json`. Queries filter by exact program/version before ranking text matches. An unreviewed school is a reference link, not an implied supported degree.
3. **Executable rules:** explicit requirement slots, alternative course combinations, selection counts, minimum-grade handling, allocation groups and enrollment prerequisites. JSON is the version-controlled source of truth; pure functions evaluate it. Never run extracted prose as code or let a model change completion flags.

For this small corpus, checked-in JSON plus in-memory keyword retrieval is simpler than embeddings. Student-specific state is separately stored in SQLite. A future larger corpus can move the same entities to PostgreSQL with full-text search; vector search can supplement retrieval but cannot replace structured checks.

The seed builder is `scripts/seed_catalog.py`. It deterministically creates separate records for two inspected bulletin years; it does not copy 2026 rules backward. Reviewed differences include B403 versus B403/B405 and additional math/specialization options. Each rule points to an inspected official source. The source `fingerprint` hashes the metadata record, not downloaded HTML; staged downloads use a distinct `content_hash` over actual HTML.

## How to add a bulletin

1. Discover edition links with `scripts/sync_bulletins.py discover` (or supply an official page saved as HTML via `--html`). This writes a directory for review, not the live app catalog.
2. Stage selected degree, basic policy, specialization, course, and GenEd pages with explicit school/year/program metadata. Confirm the fetched document actually matches that metadata. Generic extraction may include old-style navigation and requires review; dynamic College/Kelley pages may need dedicated adapters.
3. Reconcile contradictory policy language and identify unresolved exceptions. For example, the inspected CS basic page and degree page describe specialization/credit overlap at different levels; the MVP defers aggregate certification rather than guessing how to reconcile it.
4. Add reviewed structured facts and editorial chunks in the seed builder, with exact source references. Do not mark a pathway complete until every relevant layer is supported.
5. Add independent expected-result tests, rebuild the JSON, review the diff, then commit the new rule-set version.

Discovery/staging needs network access. It is deliberately not an unrestricted recursive crawler. Honor site terms, robots policies and reasonable request rates before expanding collection.

## Honest academic boundaries

- GPA, certified total/major credit counts, residency, GenEd, natural science, writing, diversity, AP/transfer awards and individual exceptions remain manual-review groups. A recorded-credit subtotal is not a graduation audit.
- In-progress courses cannot complete earned requirements. They can create conditional future recommendations; term ordering and successful completion must be confirmed.
- A201/A202 sequence conditions are flagged for review. B490 topics, unreviewed course prerequisites and unknown credit values are excluded from automatic recommendations.
- The math rule supports other MATH-M 300/400-level codes, but unreviewed course details do not become recommended courses automatically.
- Plans optimize within a small candidate set; they do not promise an optimal graduation date, live seats, a weekly timetable or department permission.
- Source links and checked results are available without a model. Optional model wording is explanatory and may still need review; it cannot mutate the rules or plans.

## Before inviting friends on a hosted instance

Use a production WSGI server behind HTTPS, set `APP_ORIGIN`, `COOKIE_SECURE=1`, an `INVITE_CODE`, and a private persistent database path. Keep the initial group small. Verify backups and deletion/retention expectations; the built-in account deletion removes active logical records, not historical operator backups. Registration has no email verification and no recovery flow yet, so clearly tell testers to use a disposable test password and contact the owner for recovery.

The current SQLite/global per-IP login limiter is suitable only for a small single-instance pilot. Proxy deployments need trusted forwarded-client-IP handling and login/signup abuse controls. Do not simply expose `server.py` publicly or start multiple independent app instances against ephemeral storage.

Start with synthetic or redacted records. Refresh reviewed sources and import a checked target-term offering list before relying on term-specific advice. Confirm the pilot user's actual bulletin applicability and compare their result to an official audit. Do not advertise a verified whole-degree or all-IUB advisor yet.

Suggested first feedback loop: Nealon runs the app locally; tests account creation, a pasted course list, a B455 eligibility question and a saved plan; then corrects data/UX issues before adding classmates' pathways.
