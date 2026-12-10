# Ask Pathway — conversational planning

Ask Pathway is the default workspace after profile setup/sign-in. Course history,
GenEd, degree progress and planning preferences provide editable context. Students
review a proposed plan in chat, apply it to their own workspace, then open
https://stellic.iu.edu/ to verify their official audit and enroll themselves.

## Provider choice

The testing integration uses Gemini 3.1 Flash-Lite through Google's OpenAI-compatible endpoint. Free-tier quotas depend on the project. Keep billing disabled for $0 testing.

**Synthetic records only:** Google's unpaid-service terms prohibit submitting sensitive, confidential or personal information and allow human review/product improvement. This configuration is for testing, not a real-student pilot. Students must explicitly accept the testing disclosure for each signed-in session. Account email and stored exact grades are excluded, but that does not make real academic history suitable for the free service.

## Enable in Render

Set `GEMINI_API_KEY` directly in Render, never in chat or source control, then redeploy. Optional `GEMINI_MODEL` defaults to `gemini-3.1-flash-lite`. No additional SDK is required. No automatic paid fallback is enabled. Test with a synthetic account, ask for a draft, and apply it explicitly.

References:
- https://ai.google.dev/gemini-api/docs/openai
- https://ai.google.dev/gemini-api/docs/pricing
- https://ai.google.dev/gemini-api/terms

## Tools and write boundaries

Read tools: requirement lookup, catalog/GenEd search, course/prerequisite check,
owned saved-plan lookup and deterministic semester options. `propose_changes`
prepares either a complete new/revised semester plan or preferences (term, credit
range, interests, excluded courses). It cannot alter transcript records or enroll.

Each proposal is validated against the current account's catalog/history. Unknown
courses/credits, repeated courses, known missing prerequisites, known unavailable
offerings, excluded courses and invalid credit loads are rejected. Unverified
policies, permissions and offerings stay visibly unresolved. Tools do not fetch
arbitrary URLs, execute SQL, accept another student's ID, or certify graduation.

Apply revalidates on the server, checks the student's revision, and atomically
writes the plan/preferences and an application receipt. It is idempotent. A changed
history invalidates stale proposals. Messages and application receipts are scoped
to the authenticated user and are included in account deletion/export behavior.

## Usage and failure behavior

Up to four model calls and four tools per round; bounded request bodies, history,
response tokens and network timeouts. Initial checked semester facts reduce extra
round-trips. Defaults: 60 provider requests/hour and 300/day shared across the app,
plus the existing student question limit. Configure `GEMINI_HOURLY_REQUEST_LIMIT`
and `GEMINI_DAILY_REQUEST_LIMIT` to lower these caps. Provider limits may be lower.

There is no automatic paid fallback or automatic upgrade. On quota/provider/tool
failure, return deterministic source-backed results and discard the pending model
proposal. Do not claim model-based plans have been tested until a real configured
provider request succeeds.

## Data sent with consent

Question and recent conversational context, selected program/bulletin, planning
preferences, course codes/statuses/credits/taken terms, relevant public requirements,
server checks and relevant owned saved plans. Account identifiers/passwords and
stored exact transcript grades are excluded from the initial model context. Text
students themselves type into chat is sent, so do not paste IU credentials or
unneeded identifying details. Academic data remains sensitive even without names.
