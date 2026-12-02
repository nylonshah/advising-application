# Validation and manual test guide

## Automated

```sh
python3 -m unittest discover -s tests -v
python3 scripts/seed_catalog.py
git diff --check
```

GitHub Actions also checks deterministic seed output on Python 3.9, 3.12 and 3.13, and validates JavaScript syntax with Node. The application itself needs no Node packages. The restricted command runner cannot start a listening server, so automated API verification uses direct WSGI requests. JavaScript syntax is checked locally with the installed JavaScriptCore runtime.

On December 2, the user-started server at `http://127.0.0.1:8000` became accessible in the in-app browser. A separate synthetic account was used to verify registration, course-list-only import/confirmation/save, visible missing-grade feedback, paused generation, generation with a complete example record, the in-app save-plan naming dialog, saved-plan persistence through sign-out/sign-in, and a source-backed B455 prerequisite question. The final inspected browser state had no console errors or warnings. The user's original course record was left unchanged.

The running Python process predated the latest backend fixes. Browser validation exercised the updated frontend against that existing server; the changed Python readiness checks and allocated-course explanations were tested through fresh in-process requests. Restart `python3 server.py` once to load Python changes before retesting the updated backend over HTTP. The app has no automatic Python hot reload.

Tests cover year-specific requirements, OR/AND prerequisites, minimum grades, honors equivalencies, in-progress conditions, transfers, missing grades, duplicate attempts, global allocation/no double counting, malformed imports, candidate filtering, credit bounds, unknown policies, optional AI failure, account isolation, CSRF/origin checks, optimistic record revisions, server-side saved-plan validation, exports and account deletion.

The hosted-model path is exercised with failure mocks, not a paid live API call. There is no configured API key assumed. An optional model explanation is not itself a verified degree audit.

## Manual local flow

1. Run `python3 server.py`; open `http://127.0.0.1:8000`.
2. Explore the read-only synthetic example. Navigate overview, course history, semester planner, source library and profile.
3. Create a test account using an independent password of at least 12 characters. No email is sent.
4. Select the correct supported bulletin in My profile. Other pathways are reference-only.
5. Import `data/example_courses.csv`. Confirm that the preview has no persistent side effect; cancel once, then confirm and save.
6. Change a grade to F, a status to in progress, and an origin to transfer. Check the corresponding progress changes after saving.
7. Generate a plan. Check credit totals, conditional prerequisites, source links and unknown term offerings. Change interests and exclude a recommended course; regenerate.
8. Save a named plan. Reload and sign out/in. The plan and records should persist.
9. Change history. The saved plan should be marked as needing reevaluation.
10. Ask about B405 with each supported bulletin. Confirm it appears as a specialization alternative only for 2026–27. Ask about an unsupported waiver and check that no approval is invented.
11. Create a second test account. It must have no access to the first account's courses, plans or conversation.
12. Export a record, submit feedback, and delete the test account through settings. Verify sign-in is no longer possible.

Check a narrow mobile viewport, keyboard navigation, long course lists, import warnings, and network/API errors. If optional AI is enabled, test its per-question consent, evidence references, behavior on unavailable service, and refusal to treat imported text as instructions.
