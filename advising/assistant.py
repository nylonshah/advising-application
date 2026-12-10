"""Deterministic reference answers when the conversational provider is unavailable."""
import re

from .engine import evaluate, eligibility, normalize_code


def retrieve(catalog, program_id, question, limit=5):
    catalog.program(program_id)
    words = set(re.findall(r"[a-z0-9]+", question.lower())) - {"what", "the", "can", "for", "and", "how", "my", "does", "take", "should", "i"}
    if not words:
        return []
    scored = []
    for chunk in catalog.data["chunks"]:
        if chunk["program_id"] != program_id:
            continue
        haystack = set(re.findall(r"[a-z0-9]+", (chunk["title"]+" "+chunk["text"]).lower()))
        score = len(words & haystack)
        if score:
            scored.append((score, chunk))
    scored.sort(key=lambda s: (-s[0], s[1]["id"]))
    return [chunk for _, chunk in scored[:limit]]


def answer(catalog, state, question):
    if not isinstance(question, str) or not 2 <= len(question.strip()) <= 1500:
        raise ValueError("Ask a question between 2 and 1,500 characters.")
    pid, rows = state["program_id"], state["courses"]
    assessment = evaluate(catalog, pid, rows)
    chunks = retrieve(catalog, pid, question)
    source_ids = {c["source_id"] for c in chunks}
    q = question.lower()
    codes = re.findall(r"\b([A-Za-z]{2,8})[\s-]*([A-Za-z])[\s-]*(\d{3})\b", question)
    parts = []
    for groups in codes[:3]:
        code = normalize_code("{}-{} {}".format(*groups))
        course = catalog.courses(pid).get(code)
        if course:
            if assessment["program"].get("engine") == "pathway-v1":
                from .pathways import prerequisite_check
                check = prerequisite_check(course, rows, state["preferences"]["term"])
            else:
                check = eligibility(course, rows)
            parts.append(code+" — "+course["title"]+". Prerequisite check: "+check["status"]+". "+" ".join(check["reasons"]))
            targets = [r for r in assessment["requirements"] if any(code in o for o in r["options"])]
            parts.append("Requirement options: "+("; ".join(r["title"] for r in targets) if targets else "No specific automated requirement slot in this bulletin."))
            if len(targets) > 1:
                parts.append("This course can be an option in more than one group, but cannot fill two slots in the same restricted allocation group. The progress check assigns it once and looks for another course for the other slot.")
            source_ids.update(r["source_id"] for r in targets)
            source_ids.add(course["source_id"])
        else:
            parts.append(code+" is outside this reviewed catalog subset. Its prerequisites and applicability need review.")
    if not parts and any(w in q for w in ("gened", "general education", "common ground")):
        gened = assessment["gened"]
        parts.append("GenEd Progress: {} of {} groups confirmed. {}".format(gened["complete"], gened["total"], "; ".join(r["title"]+": "+r["status"] for r in gened["requirements"])))
        parts.append(gened["note"])
        source_ids.update(c["source_id"] for r in gened["requirements"] for c in r["courses"])
    if not parts and any(w in q for w in ("remaining", "left", "next", "graduate", "progress")):
        remaining = [r["title"] for r in assessment["requirements"] if r["status"] == "remaining"]
        parts.append("Your confirmed record completes {} of {} automated requirement groups. Remaining groups: {}.".format(assessment["complete"], assessment["automated"], "; ".join(remaining) or "none within the automated subset"))
        parts.append("Use the semester planner to compare prerequisite-checked course combinations for your credit target.")
        source_ids.update(r["source_id"] for r in assessment["requirements"] if r["status"] == "remaining")
    if not parts and chunks:
        parts = [c["text"] for c in chunks[:3]]
    if not parts:
        parts = ["I do not have a reviewed answer to that question for your selected pathway. Try a course code, 'What requirements are left?', or a requirement name. Other degrees, minors and exceptions need additional bulletin data."]
    caveat = "This is a partial course-planning assessment. Unresolved school policies, equivalencies, GPA, residency exceptions and term offerings still need review; graduation is not verified."
    if not assessment["readiness"]["can_generate"]:
        parts.insert(0, "Your saved record contains {} completed courses without final grades. The progress check cannot confirm these courses, and semester generation is paused until their grades or statuses are corrected.".format(assessment["readiness"]["missing_grade_count"]))
    text = "\n\n".join(parts+[caveat])
    return dict(answer=text, mode="source-backed", notice=None,
                sources=[catalog.sources[s] for s in sorted(source_ids)], matches=chunks)
