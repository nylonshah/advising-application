# From a CS pilot to broad IUB advising

Prepared December 2, 2026. This is the next implementation proposal, not a claim that these schools already have automated support.

## What works now, and what does not

The current app supports selected core, specialization, and math requirement slots for **one Luddy pathway: B.S. Computer Science / Data Science**, in two bulletin editions. It does not cover all of Luddy. Kelley, O'Neill and General Education appear as reference links or unresolved groups, not executable degree audits.

The localhost preview is now accessible through the in-app browser. A running server on port 8000 was found, and live registration, course import, confirmation, saving, missing-grade feedback, generation with a complete synthetic record, plan saving, sign-out/sign-in, saved-record persistence and a prerequisite question were checked. The browser test used a separate synthetic account and did not change the student's saved course history. An in-app naming dialog now replaces the native prompt for saving plans.

The running Python process predates the latest backend edits. The updated frontend validation was verified against that existing process; updated Python checks were verified directly through fresh in-process requests. Restart the development server once to load changed Python modules. The previous socket-start restriction does not prevent inspecting a server that the user has already started.

## The inaccurate-generation problem

The inspected saved record contains 43 completed course entries, all with missing grades and missing taken-terms. The current profile selects 2026–27, which must be verified as the student's applicable bulletin rather than accepted as a default.

Previously, the evaluator excluded those entries from confirmed requirement completion, while the planner could suggest the same courses as new options. That was a product and validation failure: saving an input list was confused with having enough evidence to generate a useful plan. The initial tests did not exercise that complete workflow.

Immediate corrections in this iteration:

- Preserve course entries and unknown grades; never silently create grades.
- Display a prominent count of missing grades in the workspace and highlight affected fields.
- Warn on course-list-only imports and pause generation until completed-course evidence is corrected.
- Reserve recorded pass/external/planned courses from ordinary new-course suggestions while applicability is unresolved.
- Explain the actual requirement slot assigned to each course in a generated combination, rather than listing every slot it might hypothetically fill.
- Add regression tests for the missing-grade save/generate workflow and course-reservation behavior.

The next input improvement should support **explicit minimum-grade confirmation** for planning when a student has only a course list. For example, a student can confirm selected completed courses met a stated minimum. Store that as an attestation, not a fabricated letter grade; label resulting assessments provisional. Ask separately where a requirement needs a higher minimum. Actual grades are still needed for GPA checks. Course taken-terms are still needed for historical designations and sequencing. A student-supplied official audit can help reconcile exceptions without requiring university credentials.

## Define coverage per degree, major and year

Do not add a generic “Kelley supported” switch. Publish a coverage matrix with these dimensions: campus, school, degree, major/concentration, bulletin version, shared requirements, course data, enrollment checks, term offering coverage, and review state.

| Layer | Required behavior |
| --- | --- |
| Campus-wide IUB requirements | Reusable Common Ground rules and term-specific designation lists |
| School and degree | School core, shared goals, degree credit/GPA/residence limits and enrollment rules |
| Major or specialization | Required courses, approved option sets, concentration rules and sequences |
| Minor/certificate/second major | Additional layered requirements with explicit overlap policies |
| Student exceptions | Documented substitutions, equivalencies, waivers and their review states |

“Broad IUB support” should mean published, validated coverage for a defined list of undergraduate programs and cohorts. It should not imply every graduate/professional program, all historical bulletins, or every individual exception.

## 1. Replace CS-specific logic with a general evaluator

The current evaluator hardcodes a C– threshold, CS honors aliases, a math-course rule, and allocation groups designed around one specialization. That cannot safely become the GenEd/Kelley/O'Neill engine unchanged.

Support a declarative requirement tree with:

- Required course, all-of, any-of, choose-N, minimum credits and minimum distinct courses.
- Course filters by approved list, subject, level, campus, designation and effective term.
- Per-requirement minimum grades; GPA rules with their own included attempts and scopes.
- Residency, upper-level credit totals, repeat-credit limits and topic-specific credits.
- Prerequisite/corequisite trees with grade thresholds, concurrency and enrollment permissions.
- Explicit allowed/prohibited overlap between requirement groups, including nested groups.
- Evidence states: satisfied, conditional, not satisfied and unresolved, with an explanation for each allocated or excluded attempt.

Keep earned credits, prerequisite eligibility, designation credit and degree applicability separate. A course can earn credit without satisfying a particular requirement. A course may satisfy two allowed requirement layers while its credits count only once toward a degree total.

## 2. Separate degree cohorts, current policies and course terms

There are several independent dates:

1. The student's applicable degree/major bulletin cohort.
2. The effective date of administrative/enrollment policies.
3. The term a course was taken and its then-valid designation.
4. The target planning term and its current offerings/restrictions.

Kelley's official bulletin explicitly distinguishes degree requirements tied to program matriculation from policies that apply when implemented. The GenEd bulletin requires a course to have been approved in the term it was taken. A single `year` field attached to an entire academic profile is insufficient.

Make school/degree/major/cohort selection an explicit onboarding step. Do not default everyone to the newest bulletin. Preserve old plan versions and show which current policies or source changes affect them.

## 3. Build shared IUB course and designation data

The seed includes only a small set of CS courses and requirement-linked placeholders. Broader advising needs a campus catalog of canonical course identities, official equivalents/cross-listings, credit ranges, topics, prerequisite and corequisite expressions, and term-specific enrollment restrictions.

Add GenEd approval records keyed by **course + designation + valid term range**, with separate natural-science/lab flags where relevant. Capture composition grade minimums, breadth credit and course-count requirements, language/culture alternatives, and school implementations of shared goals. Do not infer a designation from a subject name or title.

Import official target-term course offerings separately from degree requirements. Store source and last-checked date. A catalog entry does not establish that a class is offered, open, or available to the student. Later section-level data can add timetable checks and linked-component rules.

## 4. Introduce a maintainable ingestion and review workflow

The root IUB page is a directory across multiple hosts and formats, not a ready-made academic database. Kelley and College pages have different structures and year controls from classic Luddy/O'Neill pages. Some inspected O'Neill navigation links resolve poorly, so ingestion must validate actual destination content.

Use a source registry and adapters for these layouts. Save original HTML/PDF snapshots, fetched URL, content hash, heading, school/campus, intended cohort, confirmed document cohort, fetch time and review state. Extract passages within document boundaries; avoid mixing menus and unrelated years into searchable content.

AI may draft structured rules and identify differences. A review step must resolve ambiguous policies, approve rules, and create expected-result fixtures before publishing a rule-set version. Changed sources should produce a diff and an affected-program review queue. Never automatically publish a new degree rule because a page changed.

The current JSON seed is useful for reviewable fixtures; it should not grow into one giant hand-maintained Python generator. Keep canonical reviewed rule packages by program/version. Use a relational catalog with full-text search for published source passages and relationships. SQLite can serve a single-instance early pilot; move to PostgreSQL when operating a hosted application with a broader corpus or multiple instances. Embeddings can help retrieval later, but do not solve missing rules or incorrect credit allocation.

## 5. Add schools as composed rule packages

### General Education first

Implement Common Ground as a shared layer reusable by supported undergraduate pathways. Validate historical course designations, grade thresholds, credit/course-count alternatives and overlap rules. School-specific shared-goal requirements remain separate layers.

### Kelley

Select the degree and cohort, then compose the applicable business/degree core with the student's specific major requirements, prerequisites, admission or I-Core progression conditions and relevant current policies. Add the actual majors of initial testers first. Verify major combinations and minors separately rather than assuming one business template covers every student.

### O'Neill

Select the degree first, then the major and cohort. The inspected Public Affairs bulletin has Common Ground, a Career Core, a Public Affairs Core and distinct major requirements, including experience components. Other O'Neill degrees require separate packages. GPA and admission standards can vary by degree/major; CS thresholds are not a universal default.

### Other IUB schools

Reuse the engine and shared layers, but curate their own degree/major/year packages. Publish an honest supported-program list and a way for testers to request a missing pathway. Collect the first friends' exact majors and applicable cohorts before choosing the next packages to implement.

## 6. Upgrade planning from “fill reviewed CS slots”

The planner needs to construct a complete remaining-requirement picture before choosing courses. Distinguish urgent required courses, prerequisite chains, limited offering windows, general education choices, required electives and free electives. Add target graduation term, pinned courses and explicit workload/credit preferences.

Generate several feasible plans, explain their actual allocations and tradeoffs, and let students replace a course without breaking the rest of the plan. Once mandatory requirements are covered, electives can reflect economics, arts, language or other interests across schools. Avoid filling a semester with unnecessary technical courses merely because those are the only reviewed candidates.

Report when the data or constraints cannot produce a complete plan. Keep approval questions separate from confirmed eligibility. Tie every policy claim to evidence and every recommendation to a requirement or explicit interest preference. When a student reports an inaccurate recommendation, provide a correction trace: recorded attempt → normalization → grade/evidence decision → requirement allocation → offering/enrollment check → recommendation.

## 7. Validate against real academic cases

For each supported program/cohort, maintain independently reviewed expectations and consented, de-identified student cases. Compare the evaluator to a student-provided official degree audit and investigate disagreements. Do not use one LLM's answer as the expected result for another.

Release gates include: no unrequested completed-course repeats; correct term and grade handling; no prohibited reuse or duplicate earned credits; correct cohort/policy selection; supported transfer/topic exceptions or explicit unresolved states; source traceability; and a complete browser flow for each supported pathway.

Add browser regression coverage for registration/login, course-list-only import, correction, generation, saving/reopening and stale records. Keep synthetic records isolated. The enlarged content corpus needs content tests in addition to engine unit tests: passing code tests does not establish complete or correct bulletin coverage.

## Recommended sequence

| Stage | Reviewable result |
| --- | --- |
| A. Accuracy repair | Correct saved-record handling, visible uncertainties, reliable import/save/generate flows, user's applicable cohort confirmed |
| B. Shared academic foundation | Generic rule model, shared catalog, GenEd designations and grade/credit/overlap evaluation |
| C. Three complete pilot pathways | The user's Luddy pathway plus one actual Kelley tester's major and one actual O'Neill tester's degree/major, including shared layers |
| D. Broader undergraduate coverage | Additional majors/cohorts added through ingestion, review, source-change detection and case-based validation |
| E. Invited hosted pilot | HTTPS, persistent storage/backups, invitations, account recovery, feedback and usage limits; tested across real supported pathways |

Stages B–D are a substantial data and validation project, not simply an additional scraper or a larger prompt. Keep the current Python/browser stack unless an identified requirement justifies changing it. Focus the next implementation on accurate coverage and explanations before interface expansion.

## Official sources inspected

- [IUB bulletin directory](https://bulletins.iu.edu/iub/index.html)
- [IUB General Education, 2026–27 requirements](https://bulletins.iu.edu/iub/general-education/2026-2027/requirements/index.shtml)
- [Kelley business degree requirements and policy applicability](https://bulletin.kelley.iu.edu/Undergrad/Degree)
- [Kelley explanation of bulletin selection](https://bulletin.kelley.iu.edu/Undergrad/About/About)
- [O'Neill Public Affairs degree/core/major requirements, 2026–27](https://bulletins.iu.edu/iu/spea-ugrad/2026-2027/programs/bloomington/pub-affairs.shtml)
- [O'Neill admission and major GPA distinctions, 2026–27](https://www.bulletins.iu.edu/iu/spea-ugrad/2026-2027/admission/index.shtml)
