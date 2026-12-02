# Academic advising application: development plan

Prepared December 2, 2026. This is a proposed implementation plan; the application has not been built.

## 1. Product and initial audience

Build a student-facing web application that remembers a student's academic history, identifies remaining requirements, and recommends an explainable next-semester course plan based on graduation goals and personal interests.

The core promise: **“Know what to take next, why it counts, and what still needs confirmation.”**

Start with Indiana University Bloomington, the B.S. in Computer Science, one specialization, and one bulletin year. Select the specialization and cohort shared by the first five pilot students before authoring the rule set. Additional programs and years must be explicitly marked unsupported until their rules have been reviewed. A student's applicable bulletin must be confirmed; do not automatically use the latest bulletin or infer applicability solely from class standing.

IU already provides degree audits, planning, registration, and what-if scenarios through Stellic [1]. The initial hypothesis is that students will value clearer explanations, personalized choices, and easier conversation about tradeoffs. Validate that hypothesis against both Stellic and ordinary ChatGPT use. Do not assume students will pay merely because they dislike advising appointments.

Success means a student can return to a saved profile, get a useful plan, understand its evidence, revise preferences, and save a valid alternative.

## 2. Validate before building broadly

Recruit five CS students through existing classmates and student organizations. Ask each to describe their most recent registration decision, show the tools they actually use, and identify an unresolved choice. With their permission, review a redacted course history and degree audit.

Manually produce one next-semester plan per student using official sources. Record the questions asked, errors found, time spent, and value beyond existing tools. Use consented, de-identified examples as regression fixtures; maintain synthetic cases too.

Proposed decision gate: at least three of five students find a concrete decision benefit and ask to keep or revise their plan. If the main problem is discovering course options, narrow the product accordingly rather than constructing an entire independent degree audit first.

## 3. Student workflow and screens

1. **Sign in:** email magic link; an independent account, without requiring IU system access.
2. **Set up a profile:** campus, school, degree, specialization, confirmed bulletin year, target graduation term, target semester, credit range, and academic/career interests.
3. **Enter academic history:** paste a course list or upload CSV, with manual entry always available. Capture course code, term, credits, grade, and status: completed, in progress, planned, withdrawn, or failed. Separate earned credit from prerequisite eligibility.
4. **Confirm the import:** show an editable table, ambiguous matches, missing grades, repeated courses, and unresolved external credits. Nothing extracted by AI becomes authoritative without confirmation.
5. **Review progress:** show completed, remaining, conditional, and unresolved requirements, with the specific courses allocated to each requirement and source links.
6. **Create a course plan:** return one recommended next-semester plan and one alternative, with credit totals, reasons, prerequisite checks, offering evidence, and unresolved questions.
7. **Discuss and revise:** requests such as “keep me near 12 credits” or “prioritize machine learning” update structured preferences and rerun validation. Students can pin, exclude, or replace courses.
8. **Save and export:** retain named plan versions and offer a print-friendly summary containing courses, sources, assumptions, and questions to resolve before registering.

Use five main screens: onboarding, course history, progress, planner with contextual chat, and settings. Keep public marketing and administrative review views minimal.

The MVP generates a **course plan**, not a weekly timetable. Meeting-time optimization, linked laboratory sections, live seats, and automatic enrollment are later work.

## 4. Scope of the first release

Include account login; a persistent course history; one reviewed degree pathway; a transparent progress view; next-semester recommendations; contextual follow-up questions; editable/saved plans; source citations; feedback; and account/data deletion.

For the supported pathway, cover all relevant layers: university/general education, school, major, specialization, total credits, applicable GPA thresholds, upper-level credit requirements, residency, and overlap restrictions. If any layer is unimplemented or ambiguous, label the evaluation partial and prevent a definitive graduation-completion claim.

Treat unsupported minors, dual degrees, transfer equivalencies, AP/IB awards, substitutions, exceptions, and honors variants as unresolved unless their rules and evidence are explicitly supported. Students may record these items, but recording them alone does not establish degree applicability. Distinguish student-reported approval from a reviewed documented exception.

Defer native mobile apps, university SSO/SIS integration, automated registration, all-university coverage, professor ratings, inferred course difficulty, tuition/financial-aid optimization, and a full multi-year optimizer. These are not necessary to validate the initial product.

## 5. Data strategy: a small, maintained academic knowledge base

Use official sources for different questions:

| Source | Purpose |
| --- | --- |
| Applicable academic bulletin | Degree requirements and academic policies |
| Official course descriptions and relevant current enrollment rules | Prerequisites, corequisites, credits, repeatability, restrictions |
| Official general education/designation lists | Whether a course meets a specific designation in the applicable period |
| Target-term Schedule of Classes | Evidence that a course is listed for that term and campus |
| Student-confirmed history and optional redacted official audit | Personal academic record and reconciliation |

IU directs CS students to the bulletin corresponding to their program entry year [2]. Its CS requirements include credit thresholds and limits on double counting [3]. These illustrate why merely retrieving a few pages is insufficient for a reliable progress calculation.

The Registrar publishes public schedule resources and downloadable formats, including spreadsheets [4]. Start with a manually reviewed import for the target semester; confirm access and reuse conditions before automating collection. Do not assume a public page implies a supported API. A listing is not proof of an open seat or permission to enroll.

Store source URL, heading, relevant excerpt, applicable year/term/campus, retrieval date, content hash, review state, and rule-set version. Preserve older versions for existing plans. Refresh target-term offerings before pilot use and on a documented cadence during registration; show the last checked time. When a source changes, flag affected rules for review rather than silently changing saved plans.

Author the first rules manually in version-controlled JSON and import them into the database. AI can draft extraction, but a human reviews every published rule. Use ordinary structured queries and simple text search initially; a vector database is optional future infrastructure.

## 6. Recommendation architecture

### A. Deterministic academic checks

Implement pure TypeScript functions for course normalization, requirement evaluation, prerequisite eligibility, credit allocation, and plan validation. Return structured results and evidence IDs.

Supported rule types should express all/any combinations, course counts, credit thresholds, course-level thresholds, grade minimums, equivalencies, repeat-credit caps, and overlap restrictions. Represent prerequisite AND/OR structure and permitted concurrency explicitly.

Use three-valued eligibility: eligible, ineligible, or unresolved. Do not convert missing information into a pass. In-progress prerequisites create conditional recommendations that depend on successful completion; they do not count as earned credit. An institutional override is not implied by the model.

Allocate courses across requirements using explicit overlap policies. A course may satisfy permitted nested requirements while its earned credits count only once toward total credits. Avoid a greedy first-match assignment: for the small supported pathway, bounded search over ambiguous allocations is sufficient. Detect unsupported or overly complex allocation cases and return unresolved rather than guessing.

### B. Simple plan generation

1. Evaluate remaining requirements using confirmed history.
2. Find candidate courses and classify eligibility.
3. Check target-term offering evidence; distinguish listed, not listed, and unknown.
4. Rank candidates using required status, prerequisite chains they unlock, limited future offering evidence, interests, and stated preferences.
5. Search a bounded set of combinations within the requested credit range, including corequisites and pinned/excluded courses.
6. Validate each combination and produce a recommended plan plus a meaningfully different alternative when possible.

Hard constraints are never relaxed to make a plan appear feasible. If there is no feasible plan, identify the blocking constraints and ask the student which preference to change. For example, a credit target can be adjusted explicitly; a prerequisite cannot be invented. Do not claim globally optimal or earliest graduation without a supported multi-term feasibility calculation.

Time preferences are not enforced until section-level data and timetable checks exist. Career relevance can inform ranking, but present it as a recommendation rather than a degree rule. Avoid unsubstantiated “easy class” or workload claims.

### C. LLM explanation and conversation

Give one model the confirmed profile, evaluated requirements, valid candidates/plans, and relevant reviewed source excerpts. It explains tradeoffs, summarizes progress, and converts conversational edits into schema-validated changes. The server reruns checks before saving any revised plan.

Require course IDs and source IDs in structured model outputs. Resolve links server-side and reject unsupported course additions or policy claims. Separate factual eligibility explanations from subjective fit. The LLM cannot mark a requirement complete, approve an exception, or change a rule.

Treat uploaded text and source excerpts as data, never as execution instructions. Use an allowlisted source corpus and no arbitrary model-directed network access. On model failure, return the checked plan with templated reasons; the core progress view should still work.

No multi-agent orchestration, model training, or fine-tuning is required for the MVP.

## 7. Proposed technical stack

| Component | Choice | Reason |
| --- | --- | --- |
| Application | Next.js, TypeScript, Tailwind | One codebase for web UI and server endpoints |
| Accounts and database | Supabase Auth and PostgreSQL | Managed login and persistent relational records |
| Authorization | Server checks plus PostgreSQL row-level security | Isolate each student's records |
| AI | One hosted LLM accessed server-side | Explanation, optional parsing, and conversation |
| Input validation | Zod | Validate imports, preference edits, and model responses |
| Hosting | Vercel or a comparable managed Next.js host | Straightforward deployment |
| Verification | Vitest and Playwright | Rule fixtures, integration checks, and core user journeys |

Next.js supports server route handlers, and Supabase documents Next.js integration and row-level security [5–7]. Exact package versions, model/provider, deployment plan, and current operating costs should be verified when implementation starts. This is an architecture recommendation, not a procurement commitment.

Keep credentials and model calls on the server. No separate Python service, queue, or vector service is necessary initially. Cache immutable source data and deterministic evaluations; cap chat length and per-user usage. Log model latency, token usage, and cost without logging student records.

## 8. Minimum data model

| Entity | Main fields |
| --- | --- |
| profiles | user ID, campus, supported program version, graduation goal, preferences |
| course_attempts | user ID, canonical course ID or unresolved input, term, grade, credits, status, origin |
| courses | campus, code, title, credit range, catalog applicability, equivalency/repeat metadata |
| program_versions | institution, degree, specialization, bulletin year, published rule-set version |
| requirements | program version, rule expression, allocation policy, source references |
| course_rules | prerequisites, corequisites, enrollment restrictions, effective dates, evidence |
| offerings | course, campus, term, listed state, source, last checked |
| sources | URL, excerpt/heading, applicability, retrieval date, hash, review state |
| exceptions | user, affected requirement, evidence, review state, scope |
| plans | user, input snapshot, rule-set/source versions, courses, evaluation, assumptions, timestamps |
| conversations and feedback | user, plan context, messages or reported issue |

Save the inputs and versions used for each plan so a later answer can explain why a recommendation changed. Editing history or preferences marks an old plan stale until reevaluated. Keep catalog and offering versions separate: a student's degree bulletin and the next semester's classes are different data sets.

## 9. Student data handling

Collect only information needed for planning. Do not request university credentials, student ID numbers, dates of birth, or addresses. Explain what is sent to the model and obtain consent before processing it. Start with structured lists and CSV; defer PDF/OCR uploads until the core workflow works. If document imports are later added, keep temporary files private, restrict types and sizes, and delete originals after extraction/confirmation on a documented schedule.

Send the model a pseudonymous academic summary rather than names, email addresses, or full unredacted records. Select provider retention controls deliberately before handling pilot records. Keep student history out of application logs and analytics. Test authorization for database records and any stored files. Administrative academic-content review must not grant automatic access to student records.

Provide export and deletion for histories, plans, and conversations; document backup expiry separately. Use synthetic data in development and de-identify consented test fixtures. Before any university partnership, evaluate the actual data-sharing arrangement and applicable contractual/privacy obligations; the pilot plan does not assume institutional access or establish legal compliance.

## 10. Verification and release gates

Maintain expected results independently of the code, derived from reviewed rules and, where available, redacted official audits. Compare disagreements manually; neither an LLM answer nor one student's interpretation is ground truth.

Test at least: wrong/missing bulletin; missing grade; prerequisite AND/OR; failed and withdrawn courses; in-progress conditions; repeated attempts; AP/transfer ambiguity; equivalencies; double-counting conflicts; credit/level/residency limits; special-topic identity; unavailable or unknown offerings; permission restrictions; impossible credit targets; stale plan inputs; model failure; and attempts to edit another student's records.

For release:

- All reviewed academic fixtures and hard-constraint checks pass.
- No unresolved item is presented as a confirmed completion or guaranteed enrollment.
- Every factual requirement/eligibility claim traces to a reviewed rule or student record.
- Two separate accounts cannot access each other's records or conversations.
- A student can sign in, confirm history, generate and revise a plan, return to it later, export it, and delete their data.
- Missing data, absent offerings, unsupported pathways, and model outages produce useful, explicit states.

Start with five reviewed student plans, then expand to 10–20 invited users. Track onboarding completion/time, corrections needed, material academic errors, saved plans, useful decisions reported, return visits around registration, and cost per useful plan. Zero observed errors in a small pilot is a release signal, not proof of universal accuracy.

## 11. Delivery sequence and effort estimate

These are planning estimates for one developer, not a deadline commitment. Allow roughly **80–120 focused hours**, or **8–12 weeks at about 10 hours per week**. Data interpretation may extend this estimate.

| Stage | Estimated hours | Reviewable result |
| --- | --- | --- |
| 1. Validate and select pathway | 8–12 | Five conversations, manual plans, shared cohort/specialization, explicit problem statement |
| 2. Curate academic data | 18–26 | Reviewed rules, course catalog subset, target-term offerings, independent expected results |
| 3. Build account/history/progress flow | 16–22 | Login, confirmed import, persistent records, tested requirement evaluation |
| 4. Build planner and explanations | 18–26 | Valid next-semester plan, alternative, source-backed explanations and revisions |
| 5. Pilot and harden | 20–34 | Cross-account checks, end-to-end flow, deletion/export, feedback and error fixes |

The ranges total 80–120 hours. Keep invitations limited until correctness and privacy checks pass. Publishing and setting up paid services are separate implementation decisions.

## 12. Costs, distribution, and commercial test

Set an initial **operating budget ceiling of $50 per month for the small pilot**, rather than treating it as a provider price estimate. Verify current hosting/database/model pricing, commercial-use terms, and limits before selecting plans. If the chosen combination exceeds the ceiling, keep the pilot smaller or revise the budget explicitly. Use usage caps, cached checks, and cost measurement before offering unrestricted chat.

Start distribution through classmates and relevant student organizations. Let students keep a useful plan before testing payment. A possible experiment is **$10–20 for a semester planning review or plan upgrade**, clearly labeled as proposed pricing rather than established willingness to pay. Measure actual purchases or paid commitments; compliments and survey interest are weaker evidence.

Delay billing integration, recurring subscriptions, and university sales until a useful paid offering is demonstrated. Registration is seasonal, so monthly retention and subscription demand should not be assumed.

Expand only after the initial pathway is accurate and maintainable: adjacent bulletin years, another CS specialization, a supported minor, then another degree. Each expansion is a data-and-validation project. The durable advantage is verified academic logic, an accumulated student profile, and useful decisions students can understand.

## 13. First implementation milestone

Deliver one complete path: **a supported student signs in, confirms a course list, sees an evidence-backed progress evaluation, and saves a valid next-semester course plan**. Include a deterministic explanation if AI is unavailable. Build this before broad chat features or new degree pathways.

For the next working session: recruit the five pilot students, select the shared program version, prepare the reviewed source inventory and synthetic fixtures, then scaffold the application against those fixtures. Do not encode remembered requirements from an earlier personal advising conversation as authoritative rules.

## Sources checked December 2, 2026

1. IU Student Success, Stellic: https://studentsuccess.iu.edu/stellic/index.html
2. Luddy, B.S. in Computer Science: https://luddy.iu.edu/academics/undergraduate/bs-computer-science.html
3. IU CS degree and major requirements, 2026–2027 (example of rule complexity, not the assumed pilot bulletin): https://bulletins.iu.edu/iub/sice/2026-2027/undergraduate/degree-programs/bs-computer-science/luddy-degree-major-req.shtml
4. IU Registrar, Schedule of Classes: https://registrar.indiana.edu/calendars/schedule-of-classes.html
5. Supabase Next.js quickstart: https://supabase.com/docs/guides/getting-started/quickstarts/nextjs
6. Supabase row-level security: https://supabase.com/docs/guides/database/postgres/row-level-security
7. Next.js route handlers: https://nextjs.org/docs/app/getting-started/route-handlers
