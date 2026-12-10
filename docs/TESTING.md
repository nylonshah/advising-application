# Validation

Pathway is validated at three levels: independent academic expectations, API/storage journeys, and a live browser/model walkthrough. These establish behavior for specific cases; they do not certify every generated answer or a complete degree audit.

## Reproduce the automated checks

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
python3 scripts/seed_catalog.py
python3 scripts/export_landing.py
git diff --exit-code data/catalog.json docs/pathway-demo.html
git diff --check
```

The artifact diff commands should be clean on a committed checkout. No API key, network connection, or model is needed for the Python tests. Tests create temporary databases and synthetic users, leaving existing accounts untouched. Model-response fixtures exercise tool orchestration rather than claiming live inference.

The local suite contains **162 cases: 134 pass and 28 PostgreSQL cases skip** when no disposable test database is configured. CI runs the full suite on Python 3.12 and 3.13, then runs the 28 account/API cases on PostgreSQL 17. It also checks `static/app.js` and `static/landing.js` syntax and verifies reproducible catalog/demo generation. The Actions run on the submitted commit is the authoritative CI result.

To run PostgreSQL cases yourself, install `requirements.txt` and set `TEST_DATABASE_URL` to a **disposable database named `advising_test`**. The test suite clears that database. Never use a deployed student database.

## Correctness criteria and evidence

| Area | Expected behavior / reference | Automated evidence |
| --- | --- | --- |
| Bulletin versions | CS B405 eligibility differs between the reviewed 2024–25 and 2026–27 specialization lists; Kelley math choices also differ by cohort | `test_engine.py`, `test_iub_pathways.py` |
| Academic completion | Failed, withdrawn, unknown-grade, in-progress, and external courses cannot silently become confirmed earned requirements | `test_engine.py`, `test_iub_pathways.py` |
| Allocation | Restricted slots cannot reuse the same course; repeated attempts are not counted twice | `test_engine.py` |
| Prerequisites | AND/OR groups, minimum grades, and term ordering are enforced; unresolved evidence stays conditional or unknown | `test_engine.py`, `test_iub_pathways.py` |
| GenEd | English composition needs C; other reviewed groups allow D−; approval dates, actual credits, course minima, overlap and residence matter | `test_iub_pathways.py` |
| Retrieval | Results stay within the selected school/year and do not mix another Kelley major into major requirements | `test_retrieval.py`, `test_sources.py` |
| Imports | Missing grades are preserved; CSV parsing never invents academic evidence; preview has no persistence side effect | `test_sources.py`, `test_app.py` |
| Chat tools | Unsupported courses/tools and transcript mutations are rejected; credits come from server facts, not model arithmetic | `test_chat_planner.py` |
| Screenshot regression | General CS retrieval-only profiles receive checked CS candidates; course-based GenEd groups do not become fabricated credit deficits; contradictory/non-answer replies are retried | `test_advising_guidance.py` |
| Course discovery | Topic and title searches find electives without repeating courses already recorded or in the current draft; compact course codes resolve | `test_plan_refinement.py` |
| Conversational refinement | Add/remove edits preserve all other courses; an unsaved draft remains editable; ambiguous plans require a choice; incompatible academic profiles cannot be overwritten | `test_plan_refinement.py`, `test_app.py` |
| Saving | A proposal does not write until Apply; stale revisions, other users' proposals and forged plans are rejected; repeated Apply is idempotent | `test_app.py`, `test_postgres.py` |
| Persistence and privacy | Account-isolated history, plans and conversations; CSRF/origin enforcement, password hashing, export and deletion | `test_app.py`, `test_postgres.py` |
| Instructor evidence | Compare exact semesters, weight GPA by graded counts, preserve sample sizes, skip suppressed rows, label synthetic data; imports stay private | `test_instructors.py`, `test_app.py` |
| Provider failures | Local mode blocks remote URLs and sends no hosted key; remote requests require consent; outages discard pending proposals | `test_retrieval.py`, `test_chat_planner.py`, `test_app.py` |

Academic expectations are encoded as explicit assertions against the reviewed public rules, not merely “no exception occurred.” Every structured requirement/course source reference must resolve. Public evidence lives in `data/catalog.json`, `data/iub_catalog.json`, and `data/bulletin_corpus.json.gz`. These checks do not independently establish that every extracted rule matches every university exception.

## Observed live verification

The local app was exercised in a browser using synthetic records and **real Qwen3-4B Q4_K_M inference through llama.cpp on CPU**:

1. The advisor used course history and bulletin context to return a draft with official source links.
2. An initial model reply incorrectly described three 3-credit courses as 15 credits. The saved plan correctly totaled 9. This finding led to verified credit totals in tool results/proposal cards, a conflicting-total correction, and a regression test.
3. A follow-up requested CSCI-B 461. The model prepared a 12-credit replacement; the prerequisite remained conditional on successful completion of the in-progress course.
4. Applying the revision replaced the existing plan rather than duplicating it. Reload, app/model restart, and logout/login preserved the conversation and plan.
5. An instructor comparison used only fictional imported data: separate Spring 2026 and Fall 2025 outcomes, visible sample sizes and synthetic labels. The model did not represent these as real IU results.

CPU planning requests took roughly 1–3 minutes; an early browser request took about 195 seconds. Metal acceleration could not be verified in the restricted execution environment. Hosted Gemini success is not established by these local model tests.

A subsequent live browser check started from a four-course, 12-credit synthetic saved plan. Qwen added CSCI-B 461 while keeping all four courses (15 credits), then refined that unsaved draft by removing CSCI-B 403 (12 credits). The preview showed exactly the addition/removal and retained courses. Apply updated the same saved plan; reload confirmed one plan with the expected four courses. Conditional prerequisites stayed visible, typed questions survived navigation, and the inspected browser console had no warnings/errors.

The screenshot regression was also retested against real local Qwen using the demo account’s general-CS 2024–25 profile and saved conversation. “What CS courses would you recommend?” returned B403, B405, B455 and B461 with an explicit unknown-offerings caveat and no plan write. The fictional 12-credit plan was verified in both the signed-in demo and public sample workspace.

The welcome screen and standalone product tour are also manually checked after UI edits. The tour's school selection, recommendation, refinement, sample-save and reset controls are scripted; those interactions are not evidence of model correctness or database writes.

## Repeat the presentation acceptance check

Start the [local demo](LOCAL_DEMO.md), then use a synthetic account:

1. Sign in; check school → major → year in Account. Explain the editable course context and CSV preview.
2. Ask: “Help me plan Spring 2027 with 12 to 15 credits. Use my history and the relevant bulletin. Prepare a draft I can review.”
3. Inspect course codes, total credits, selected-year source links, and conditional/unknown prerequisites. Compare at least one recommendation with the linked official passage. Verify My plan has not changed yet.
4. Ask for a smaller load. Review the revised draft and click Apply. Open My plan and check the exact courses/total.
5. Reload and sign out/in. Confirm the same plan and conversation persist.
6. Open My courses → Progress and planning tools → GenEd Progress. Explain unresolved evidence and partial coverage.
7. Open `/landing.html`; exercise all three schools through refinement, sample save, and reset. Repeat with downloaded `docs/pathway-demo.html` while the server is stopped.

For future real-student validation, compare a consented, redacted transcript and proposed plan against an official Stellic audit and the applicable bulletin. Record each disagreement and its resolution as a new regression case. That comparison has **not** been completed across all supported programs; no graduation accuracy percentage is claimed.
