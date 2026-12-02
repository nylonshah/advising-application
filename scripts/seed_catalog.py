"""Rebuild the reviewed factual seed. No network or student data required.

Sources were inspected through the official bulletin on 2026-12-02. These
are structured facts and short editorial summaries, not copied HTML pages.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKED = "2026-12-02"


def build():
    sources, programs, courses = [], [], []
    for year in ("2024-2025", "2026-2027"):
        base = "https://bulletins.iu.edu/iub/sice/" + year + "/undergraduate/"
        urls = {
            "major": ("CS degree and major requirements", "degree-programs/bs-computer-science/luddy-degree-major-req.shtml"),
            "specialization": ("CS Data Science specialization", "degree-programs/bs-computer-science/data-science.shtml"),
            "basic": ("CS basic degree requirements", "degree-programs/bs-computer-science/basic-degree-req.shtml"),
            "courses": ("Computer Science course catalog", "courses/computer-science.shtml"),
        }
        for kind, (title, path) in urls.items():
            sources.append(dict(id=year+":"+kind, title=title, year=year, school="Luddy", campus="Bloomington", url=base+path, checked_at=CHECKED, review_status="seed-reviewed", kind=kind))

        def req(rid, title, options=None, count=1, group=None, kind="major", note="", **extra):
            return dict(id=rid, title=title, options=options or [], count=count, allocation_group=group, source_id=year+":"+kind, note=note, **extra)

        # Slots in the same allocation group cannot reuse a course. Major-wide
        # credit aggregates are separate from allocation into requirement slots.
        intro = [["CSCI-C 200"], ["CSCI-C 211"]]
        if year == "2026-2027":
            intro.append(["CSCI-A 201", "CSCI-A 202"])
        requirements = [
            req("intro", "Introductory programming", intro, group="major-slots", note="The A201/A202 route requires manual sequence review." if year == "2026-2027" else ""),
            req("systems", "Introduction to software systems", [["CSCI-C 212"]], group="major-slots"),
            req("discrete", "Discrete structures", [["CSCI-C 241"]], group="major-slots"),
            req("structures", "Data structures", [["CSCI-C 343"]], group="major-slots"),
            req("career", "Career development", [["CSCI-Y 395"]], group="major-slots"),
            req("algorithms", "Specialization: algorithms", [["CSCI-B 403"]] + ([["CSCI-B 405"]] if year == "2026-2027" else []), group="major-slots", kind="specialization"),
            req("database", "Specialization: database concepts", [["CSCI-B 461"]], group="major-slots", kind="specialization"),
            req("mining-ml", "Specialization: data mining or machine learning", [["CSCI-B 365"], ["CSCI-B 455"]], group="major-slots", kind="specialization"),
            req("ds-elective", "Specialization: additional elective", [[c] for c in ["CSCI-B 351", "CSCI-B 365", "CSCI-B 455", "CSCI-C 311", "CSCI-P 434", "CSCI-P 462"] + (["DSCI-D 321", "DSCI-D 351"] if year == "2026-2027" else [])], group="major-slots", kind="specialization", note="Must be different from the mining/ML selection. GenAI B490 requires topic verification and is not automated."),
            req("theory-stats", "Specialization: theory, verification, or statistics", [[c] for c in ["CSCI-B 401", "CSCI-P 415", "STAT-S 350"] + (["MATH-M 365"] if year == "2026-2027" else [])], group="major-slots", kind="specialization"),
            req("calculus", "Mathematical science: Calculus I", [["MATH-M 211"]], group="major-slots"),
            req("math-choice", "Mathematical science: two additional courses", [[c] for c in ["MATH-M 212", "MATH-M 301", "MATH-M 303", "MATH-M 311", "MATH-M 365", "MATH-T 336", "MATH-T 403", "ECON-E 370", "PHIL-P 251", "STAT-S 350", "STAT-S 352"] + (["STAT-S 330"] if year == "2026-2027" else [])], count=2, group="major-slots", note="Math courses cannot also fill specialization slots. Other MATH-M 300/400-level courses are matched by code."),
            req("gened", "General education and course designations", kind="basic", review_required=True, note="Term-specific designations, world language/culture options, residence and overlap rules require an official audit review."),
            req("school", "Luddy natural science, diversity, intensive writing", review_required=True, note="School requirements are not yet automated. Natural science rules differ by bulletin year."),
            req("credit-audit", "Total/major credits, GPA, residence, exceptions", kind="basic", review_required=True, note="120 total credits; 30 credits at the 300–400 level; 45 major credits including 26 at 300+; GPA and residence require a complete reviewed record. Aggregate and repeat-credit policies are not certified in this MVP."),
        ]
        programs.append(dict(id="iub-cs-ds-"+year, year=year, campus="Bloomington", school="Luddy", degree="B.S. Computer Science", specialization="Data Science", title="Computer Science · Data Science", version="2026-12-02.1", coverage="partial", requirements=requirements))
        # Each prerequisite is an AND of OR groups; empty means no mandatory
        # prerequisite stated in this reviewed catalog entry. None = unreviewed.
        entries = [
            ("CSCI-C 200", "Introduction to Computers and Programming", 4, [], ["programming"]),
            ("CSCI-C 211", "Introduction to Computer Science", 4, [], ["programming"]),
            ("CSCI-A 201", "Introduction to Programming I", 4, [], ["programming"]),
            ("CSCI-A 202", "Introduction to Programming II", 4, [["CSCI-A 201", "CSCI-A 304"]], ["programming"]),
            ("CSCI-C 212", "Introduction to Software Systems", 4, [["CSCI-C 200", "CSCI-C 211"]], ["software"]),
            ("CSCI-C 241", "Discrete Structures for Computer Science", 3, [["CSCI-C 200", "CSCI-C 211"]], ["mathematics"]),
            ("CSCI-C 343", "Data Structures", 4, [["CSCI-C 212"], ["CSCI-C 241"]], ["algorithms", "software"]),
            ("CSCI-Y 395", "Career Development for CSCI Majors", 1, [], ["career"]),
            ("CSCI-B 351", "Introduction to Artificial Intelligence", 3, [["CSCI-C 200", "CSCI-C 211"]], ["ai", "machine learning"]),
            ("CSCI-B 365", "Introduction to Data Analysis and Mining", 3, [], ["data science", "machine learning", "finance"]),
            ("CSCI-B 401", "Fundamentals of Computing Theory", 3, [["CSCI-C 212"], ["CSCI-C 241"]], ["theory"]),
            ("CSCI-B 403", "Introduction to Algorithm Design and Analysis", 3, [["CSCI-C 241"], ["CSCI-A 310", "CSCI-C 343"], ["MATH-M 212"]], ["algorithms"]),
            ("CSCI-B 405", "Applied Algorithms", 3, [["CSCI-C 343"]], ["algorithms"]),
            ("CSCI-B 455", "Principles of Machine Learning", 3, [["MATH-M 211"], ["CSCI-C 200", "CSCI-C 211"]], ["machine learning", "ai", "finance"]),
            ("CSCI-B 461", "Database Concepts", 3, [["CSCI-C 241"], ["CSCI-A 310", "CSCI-C 343"]], ["data science", "databases"]),
            ("CSCI-C 311", "Programming Languages", 4, [["CSCI-C 212"], ["CSCI-C 241"]], ["software", "theory"]),
            ("CSCI-C 322", "Object-Oriented Software Methods", 4, [["CSCI-C 212"]], ["software"]),
            ("CSCI-C 335", "Computer Structures", 4, [["CSCI-C 212"], ["CSCI-C 241"], ["CSCI-C 291"]], ["systems"]),
            ("CSCI-P 415", "Introduction to Verification", 3, [["CSCI-C 311"]], ["theory", "software"]),
            ("CSCI-P 434", "Distributed Systems", 4, [["CSCI-A 310", "CSCI-C 343"]], ["systems", "databases"]),
            ("CSCI-P 462", "Database Application Design and Implementation", 3, [["CSCI-B 461"]], ["data science", "databases"]),
            ("CSCI-P 465", "Software Engineering for Information Systems I", 3, [["CSCI-A 310", "CSCI-C 343"]], ["software"]),
        ]
        for code, title, credits, prereqs, tags in entries:
            courses.append(dict(code=code, title=title, credits=credits, year=year, prerequisites=prereqs, tags=tags, source_id=year+":courses", prerequisite_note="Programming experience is recommended." if code == "CSCI-B 365" else ""))
        # These are requirement-linked course identifiers. Their credit values
        # and enrollment prerequisites have not been independently reviewed.
        for code in sorted({c for r in requirements for o in r["options"] for c in o} - {e[0] for e in entries}):
            courses.append(dict(code=code, title=code+" · catalog details pending", credits=None, year=year, prerequisites=None, tags=[], source_id=year+":major", prerequisite_note="Verify the current course description before enrolling."))
    gened = dict(id="2024-2025:gened", title="IUB Common Ground requirements", year="2024-2025", school="General Education", campus="Bloomington", url="https://bulletins.iu.edu/iub/general-education/2024-2025/requirements/index.shtml", checked_at=CHECKED, review_status="reference-only", kind="gened")
    sources.append(gened)
    directory = [
        dict(school="Luddy", year=y, url="https://bulletins.iu.edu/iub/sice/"+y+"/index.shtml") for y in ("2024-2025", "2026-2027")
    ] + [
        dict(school="College of Arts and Sciences", year="2026-2027", url="https://bulletin.college.indiana.edu/?bulletin_term=4268"),
        dict(school="Kelley", year="2026-2027", url="https://bulletin.kelley.iu.edu/Undergrad/About"),
        dict(school="Education", year="2026-2027", url="https://bulletins.iu.edu/iub/educ-ugrad/2026-2027/index.shtml"),
        dict(school="Jacobs Music", year="2026-2027", url="https://bulletins.iu.edu/iub/music/2026-2027/index.shtml"),
        dict(school="O'Neill", year="2026-2027", url="https://bulletins.iu.edu/iu/spea-ugrad/2026-2027/index.shtml"),
        dict(school="Public Health", year="2026-2027", url="https://bulletins.iu.edu/iub/phb/2026-2027/index.shtml"),
        dict(school="General Education", year="2024-2025", url=gened["url"]),
    ]
    # Editorial retrieval chunks preserve metadata boundaries and source IDs.
    chunks = []
    for p in programs:
        for r in p["requirements"]:
            body = r["title"]+". "+r["note"]+" Options: "+"; ".join(" + ".join(o) for o in r["options"])
            chunks.append(dict(id=p["id"]+":"+r["id"], program_id=p["id"], year=p["year"], source_id=r["source_id"], title=r["title"], text=body, review_status="seed-reviewed"))
    for s in sources:
        s["fingerprint"] = hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()
    return dict(schema_version=1, checked_at=CHECKED, root_url="https://bulletins.iu.edu/iub/index.html", programs=programs, courses=courses, sources=sources, chunks=chunks, directory=directory)


if __name__ == "__main__":
    target = ROOT / "data" / "catalog.json"
    target.write_text(json.dumps(build(), indent=2, ensure_ascii=False)+"\n")
    print("Wrote reviewed seed:", target)
