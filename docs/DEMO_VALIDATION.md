# Local demo validation

## Observed application flow

The live tests used Qwen3-4B Q4_K_M through llama.cpp on CPU, with an explicitly synthetic local account. Model requests were real; responses were not fixtures.

| Check | Observed result |
|---|---|
| Local model reply | Successful real inference without a hosted API key |
| Advising with course history and bulletin context | Produced a draft and official source links |
| Credit arithmetic | Initial model prose incorrectly called three 3-credit courses 15 credits; server saved 9 and flagged the shortfall |
| Credit safeguard added | Proposal tool now returns verified totals; proposal UI shows them; detected conflicting total claims are corrected; covered by a regression test |
| Apply | Saved only after the explicit Apply action |
| Refinement | Asked to add CSCI-B 461 to the same three courses; model proposed a checked 12-credit replacement |
| Replace instead of duplicate | Applying the revision left exactly one saved plan |
| Prerequisite uncertainty | Saved plan displayed B 461 as conditional on successful completion/grade confirmation of its prerequisite |
| Server restart | Account session, conversation and saved plan remained available after app/model restart |
| Logout/login | Revised 12-credit plan reopened successfully |
| Data isolation | Existing automated account tests verify ownership, CSRF, stale revisions, and idempotent application |

## Automated checks

The local suite ran 122 cases: 98 passed and 24 PostgreSQL integration cases were skipped because no disposable PostgreSQL test database was configured. New checks cover local provider payloads, blocking remote URLs in local mode, school/year isolation, excluding other Kelley major pages, and verified credit totals.

This is a demonstration of tested scenarios, not a complete validation of all academic advice. The observed arithmetic error demonstrates why model prose must remain reviewable and concrete calculations belong in application code.

## Boundaries

- CPU inference with retrieved bulletin context took about 195 seconds for the first browser planning request. GPU execution could not be verified because the agent environment denied Metal command-queue initialization.
- Published bulletin passages are retrieved locally. Term schedule availability, seats and section times are not verified.
- Additional Luddy degree profiles use retrieval-only advising and do not have complete encoded major audits.
- CSV import exists; PDF transcript extraction is not implemented.
- The local SQLite database is independent of Render's PostgreSQL database.
