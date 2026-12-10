# Instructor evidence in Pathway

## What the repository contributes

Reviewed: https://github.com/Msde-7/iu-enrollment-plus

Its MIT-licensed extension overlays Stellic with course/instructor grade statistics, syllabus links and RateMyProfessors ratings. Its README and privacy policy explicitly say it bundles no grade data: users sign in to the IU Registrar themselves and download reports into their browser.

The relevant source interfaces are:

- `extension/lib/registrar.js`: obtains term-specific Registrar CSV reports with the user's browser session.
- `extension/lib/grades.js`: parses `TERM`, `TERM DESCRIPTION`, `SUBJECT`, `COURSE`, `INSTRUCTOR NAME`, grade counts, `W`, `WX` and `SMALL CLASS NOTATION`.
- `extension/lib/types.js`: defines the extension's cumulative course/instructor summaries.
- `extension/background.js`: queries an unofficial RMP GraphQL endpoint and caches profile-wide ratings.

Pathway implements the Registrar CSV adapter independently in Python. It does not bundle the extension, copy its RMP client, access Chrome storage, or collect IU credentials.

## Why a CSV bridge

The extension's existing summaries combine terms and retain a latest-term label. A cumulative average with a last-taught label is **not** a Spring 2026 result. Pathway preserves course + instructor + exact semester before calculating statistics, so the advisor can answer a specifically dated comparison without mixing semesters.

Grade distributions and professor reviews answer different questions. Historical GPA is not teaching quality, causal evidence about an instructor, a promised personal grade, or a future teaching assignment. Current sections and instructors still need checking in Stellic.

## Use it

1. Open My courses → Professor & grading history.
2. Follow the IU Registrar link, sign in yourself and download the grade-distribution CSV for the relevant term. Do not give Pathway your IU password or browser session.
3. Choose the CSV and preview it. Confirm before saving the summaries to your account.
4. Ask: “Compare CSCI-B 365 instructors in Spring 2026. Show sample sizes and any limitations.”

A separate, clearly marked synthetic example is available for demonstrating this workflow. Its invented instructor names and numbers must not be presented as real IU outcomes. The preview does not save anything; the confirmation step does. There are no real instructor datasets bundled with Pathway.

## Data and calculations

- Fixed source: Bloomington Registrar report; user-imported, not independently authenticated by Pathway.
- Instructor summaries keep each semester separate, including when the same instructor taught in multiple semesters.
- GPA weights each letter-grade count by grade points. W/WX are counted separately, excluded from graded-student and GPA denominators.
- A share includes A+, A and A− among letter-graded students.
- Suppressed small-class rows are omitted. Missing terms yield no evidence, not a zero rating.
- Where section numbers are provided, duplicate rows for that instructor/section are ignored. Reimporting replaces course/semester partitions rather than doubling counts.
- Imports are account-scoped, included in data export and removed with account deletion. Raw CSV text is not retained on the server.
- Co-taught sections and differing student cohorts can confound comparisons. There is no automatic “best professor” score.

## LLM integration

`get_instructor_history(code, term)` returns imported evidence for the authenticated user. It includes sample sizes, exact terms, provenance, synthetic flags, unverified future assignments, and explicit interpretation limits. A small course/term index tells the model which evidence exists; detailed summaries are only sent when the tool is called.

The assistant must distinguish synthetic examples from real reports, call the tool before naming/comparing instructors, and avoid claiming an instructor is teaching the planned term. It cannot fetch arbitrary reports or make RMP requests. Local inference remains on the Mac. Hosted Gemini consent mentions instructor summaries; its free testing setup is for synthetic records only.

## RateMyProfessors

Live numeric RMP ratings are **not integrated**. The extension's unofficial GraphQL endpoint is not a supported provider API or a grant of data rights. RMP's current terms require permission for automated scraping and restrict reuse. Pathway offers a link for students to read reviews independently. A future numeric-rating connector should use an authorized source and retain profile URL, match verification, review count, date, and course/term scope where available. Profile-wide ratings must never be labeled “last Spring's B365 reviews.”

References:
- https://www.ratemyprofessors.com/terms-of-use
- https://gradedistribution.registrar.indiana.edu/
- https://github.com/Msde-7/iu-enrollment-plus/blob/main/PRIVACY.md

## Validation

Tests cover weighted counts, withdrawal handling, exact-term selection, missing evidence, suppression, invalid counts, confirmation, CSRF, idempotent import, account isolation, model-context isolation, export and account-deletion cascade. The browser preview was checked with synthetic records without importing them into the active user's account.

### Observed local model check

A real Qwen request completed in approximately 67 seconds using only the synthetic fixture. It called the instructor-history tool, returned Spring 2026 sample sizes of 40 for each invented instructor, reported GPAs of 3.32 and 3.20, and explicitly identified the results as synthetic. It did not combine the separate Fall 2025 fixture into the requested Spring results and did not claim RMP scores or future teaching assignments. No real IU report was downloaded during this integration.
