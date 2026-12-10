# Academic coverage

| School | Program index | Cohorts | Automated evidence |
| --- | --- | --- | --- |
| Kelley | 12 primary B.S. Business majors; year-specific co-majors | 2024–25, 2025–26, 2026–27 | Pre-I-Core C minimums, year-specific math choices, standard/honors I-Core track components, other required courses, published major course groups and selected elective credit/upper-level minima |
| O’Neill | Eight B.S.P.A. majors; B.S.A.M.; B.S.H.M.P.; joint B.S.E.S.; joint B.A. Environmental and Sustainability Studies | Same three cohorts | Published core/major course groups; foundational B.S.E.S. sequences; B.A. foundational choice groups |
| Luddy | Reviewed B.S. CS / Data Science specialization, plus additional CS, Data Science, Informatics, ISE and Computer Engineering profiles | Encoded CS rules for 2024–25 and 2026–27; retrieved profiles across 2024–27 where published | Selected CS/math rules; additional profiles are retrieval-only and have no complete encoded audit |
| Shared GenEd | Common Ground | 2024–25, 2025–26, 2026–27 | Seven progress groups using historical approval lists, taken terms, actual credits, minimum grades, natural-science designation, math exclusion and residence |

## Evidence states

Complete requires the evidence encoded by that requirement. Provisional means a student-confirmed minimum grade, missing taken term, unresolved approved topic or missing required campus evidence. In progress requires successful completion. Needs review identifies policies not encoded. No overall graduation-complete state exists.

External/AP/IB awards, ICC milestones, placement/waivers, accelerated language or approved study abroad need official equivalency review. Special-topic and abroad school courses are excluded from automatic matching when their applicability is uncertain. Aggregated GPA and total degree-applicable credit rules are not certified.

O’Neill category restrictions, Arts Management list distributions, concentration approval and College CASE rules remain explicit review items where not encoded. The existence of a program in the index does not mean every degree policy is automated. Kelley BIDS/Music Business joint degrees and double-primary-major adjustments are not included in this pilot.

## Updating sources

Install `requirements-ingest.txt`, run `scripts/fetch_iub_sources.py`, then `scripts/build_iub_catalog.py`. Original public HTML stays in ignored staging. Normalized facts live in `data/iub_catalog.json`; rules are stored per school and cohort. Review changed groups and run the academic regression suite before publishing. New bulletin years must be deliberately added, never copied backward or inferred from a student's current year.

For the searchable public passages, install `requirements-ingest.txt` and run `python3 scripts/build_bulletin_corpus.py`. It crawls reachable Luddy undergraduate degree/course pages and the existing Kelley/O’Neill source inventory. Review the reported failures and source metadata before committing `data/bulletin_corpus.json.gz`; staged HTML stays ignored. See LOCAL_DEMO.md for corpus scope.
