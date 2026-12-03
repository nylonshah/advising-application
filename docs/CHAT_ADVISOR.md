# Ask Pathway — conversational planning

Ask Pathway is the default workspace after profile setup/sign-in. Course history,
GenEd, degree progress and planning preferences provide editable context. Students
review a proposed plan in chat, apply it to their own workspace, then open
https://stellic.iu.edu/ to verify their official audit and enroll themselves.

## Provider choice

The invited pilot uses Groq's Free plan with `openai/gpt-oss-120b`, a production
model supporting local function calling. Free access is quota-limited, shared
across the owner's project and not an unlimited production commitment. Inspect
current organization limits in Groq Console; keep billing disabled for the $0 pilot.
Gemini has a free tier too, but unpaid-service data use makes it a less suitable
starting choice for student academic context. Recheck terms before broad launch.

Official references reviewed December 3, 2026:
- https://console.groq.com/docs/billing-faqs
- https://console.groq.com/docs/models
- https://console.groq.com/docs/tool-use/local-tool-calling
- https://console.groq.com/docs/rate-limits
- https://console.groq.com/docs/your-data
- https://ai.google.dev/gemini-api/docs/pricing
- https://studentsuccess.iu.edu/stellic/index.html

## Enable in Render

1. Create a free Groq account. Leave the organization on the Free plan.
2. Create an API key yourself and place it directly in Render's environment as
   `GROQ_API_KEY`. Never paste it into chat, a GitHub file or a client-side setting.
3. Optional: set `GROQ_MODEL` (default `openai/gpt-oss-120b`).
4. Save/redeploy. Sign in to Pathway, accept the per-conversation AI disclosure,
   then ask it to prepare a semester plan. Verify that a proposed-changes card
   appears and that no plan is written until Apply.
5. Check Groq's Data Controls, including zero-data-retention options. Inference
   content is not retained by default, with documented reliability/abuse exceptions.

No additional Python dependency is needed. API requests go only to Groq's fixed
HTTPS chat-completions endpoint. The provider key never reaches a browser.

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
plus the existing student question limit. Configure `GROQ_HOURLY_REQUEST_LIMIT`
and `GROQ_DAILY_REQUEST_LIMIT` to lower these caps. Provider limits may be lower.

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
