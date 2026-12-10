# Chat configuration and boundaries

## Local model (demonstrated)

The [local demo](LOCAL_DEMO.md) runs Qwen3-4B Q4_K_M through llama.cpp. Set `LLM_PROVIDER=local` when starting the app independently. `LOCAL_LLM_URL` defaults to `http://127.0.0.1:8081/v1/chat/completions`; `LOCAL_LLM_MODEL` defaults to `pathway-local`. Remote hosts are rejected in this mode. The launcher sets these options and a persistent local database automatically. Course context goes to the loopback model, with no hosted fallback.

## Gemini (optional hosted testing)

Set `GEMINI_API_KEY` in Render's environment settings and redeploy; never commit it. `GEMINI_MODEL` defaults to `gemini-3.1-flash-lite`. No SDK is required. Availability and quotas depend on the provider; this path has mocked tests but is not the verified live demo.

Use synthetic records with the unpaid service. The UI requires consent before academic context is sent and discloses possible provider review. Account email and exact stored transcript grades are omitted; text the student types into chat is still sent. Provider references: [compatible endpoint](https://ai.google.dev/gemini-api/docs/openai), [pricing](https://ai.google.dev/gemini-api/docs/pricing), [terms](https://ai.google.dev/gemini-api/terms).

## Tools and writes

Read tools search bulletins/catalogs, inspect requirements and prerequisites, retrieve owned plans, calculate semester options, and compare imported instructor history. `propose_changes` prepares a new plan or planning-preference changes. `revise_plan` edits an existing saved plan or a fresh unsaved draft through explicit additions/removals, preserving the other courses. Students can select a plan in chat or open it with Refine in chat. Multiple matching plans require a choice. A server-derived preview shows added, removed and retained courses, credit totals, preference changes, and unresolved prerequisites. It cannot edit transcript records, enroll students, run SQL, or fetch arbitrary URLs.

The server validates known courses, credits, prerequisites, exclusions, offering evidence and credit limits. Unknown policies stay unresolved. Apply revalidates the proposal, checks ownership and the record revision, then atomically saves the change and receipt. Repeated Apply does not duplicate a plan. All reads/writes are scoped to the authenticated account.

Requests have bounded context, tools, tokens and timeouts. Hosted requests also have shared app limits (defaults: 60/hour, 300/day; configurable via `GEMINI_HOURLY_REQUEST_LIMIT` and `GEMINI_DAILY_REQUEST_LIMIT`). On failure the app discards pending changes and labels reference results as **not an AI reply**. No automatic paid fallback exists.

Course-recommendation questions receive checked catalog options even for retrieval-only majors. Pure recommendation requests use those prefetched facts directly, without a redundant model tool loop. Plan changes retain the tool loop and explicit Apply boundary. GenEd context separates remaining credit minima from course/designation conditions, and explicit contradictory remaining-credit claims trigger one correction attempt. An unverified reply falls back to labeled checked options rather than inventing requirements.
