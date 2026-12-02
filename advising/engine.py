"""Pure academic checks. AI never changes these results."""
import copy
import itertools
import re

GRADES = {"A+": 4.0, "A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7, "C+": 2.3, "C": 2.0, "C-": 1.7, "D+": 1.3, "D": 1.0, "D-": 0.7, "F": 0.0}
STATUSES = {"completed", "in_progress", "planned", "withdrawn", "failed"}
HONORS = {"CSCI-H "+n: "CSCI-C "+n for n in ("200", "211", "212", "241", "311", "335", "343")}


def normalize_code(value):
    if not isinstance(value, str):
        raise ValueError("Enter a course code, for example CSCI-C 343.")
    match = re.fullmatch(r"\s*([A-Za-z]{2,8})[\s-]*([A-Za-z])[\s-]*(\d{3})\s*", value)
    if not match:
        raise ValueError("Invalid course code: " + value[:50])
    return "{}-{} {}".format(*[p.upper() for p in match.groups()])


def canonical(code):
    return HONORS.get(code, code)


def validate_history(rows):
    if not isinstance(rows, list) or len(rows) > 300:
        raise ValueError("Course history must contain at most 300 rows.")
    clean = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each course must be a record.")
        code = normalize_code(row.get("code", ""))
        grade = str(row.get("grade", "")).strip().upper()
        if grade not in set(GRADES) | {"", "P", "S", "W", "I", "NR"}:
            raise ValueError("Unsupported grade for " + code)
        status = row.get("status", "completed")
        if status not in STATUSES:
            raise ValueError("Invalid course status.")
        raw_credit = row.get("credits")
        try:
            credit = None if raw_credit in (None, "") else float(raw_credit)
        except (TypeError, ValueError):
            raise ValueError("Credits must be a number.")
        if credit is not None and not 0 < credit <= 20:
            raise ValueError("Credits must be greater than zero and at most 20.")
        origin = row.get("origin", "iu")
        if origin not in {"iu", "transfer", "ap_ib"}:
            raise ValueError("Invalid credit origin.")
<<<<<<< HEAD
        campus = row.get("campus", "unknown")
        if campus not in {"unknown", "bloomington", "other_iu", "external"}:
            raise ValueError("Invalid campus.")
        confirmed = row.get("confirmed_min_grade", "")
        if confirmed not in {"", "C", "C-", "D-"}:
            raise ValueError("Invalid minimum-grade confirmation.")
        clean.append(dict(code=code, grade=grade, credits=credit, status=status, term=str(row.get("term", ""))[:40], origin=origin, topic=str(row.get("topic", ""))[:160], campus=campus, confirmed_min_grade=confirmed))
=======
        clean.append(dict(code=code, grade=grade, credits=credit, status=status, term=str(row.get("term", ""))[:40], origin=origin, topic=str(row.get("topic", ""))[:160]))
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3
    return clean


def _maps(rows):
    completed, conditional = {}, {}
    for row in rows:
        code = canonical(row["code"])
        if row["origin"] != "iu":
            continue
        if row["status"] == "completed" and GRADES.get(row["grade"], -1) >= 1.7:
            if code not in completed or GRADES[row["grade"]] > GRADES[completed[code]["grade"]]:
                completed[code] = row
<<<<<<< HEAD
        elif row["status"] == "in_progress" or (row["status"] == "completed" and row["grade"] in {"", "I", "NR"} and GRADES.get(row.get("confirmed_min_grade"), -1) >= 1.7):
=======
        elif row["status"] == "in_progress":
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3
            conditional[code] = row
    return completed, conditional


def history_readiness(rows):
    """A saved record is not necessarily sufficient evidence for planning."""
    missing = [dict(code=r["code"], row=index+1, reason="Completed course has no final grade.")
               for index, r in enumerate(rows)
<<<<<<< HEAD
               if r["status"] == "completed" and r["origin"] == "iu" and r["grade"] in {"", "I", "NR"} and not r.get("confirmed_min_grade")]
=======
               if r["status"] == "completed" and r["origin"] == "iu" and r["grade"] in {"", "I", "NR"}]
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3
    return dict(can_generate=not missing, missing_grade_count=len(missing), issues=missing)


def requirement_options(requirement, codes):
    options = copy.deepcopy(requirement["options"])
    if requirement["id"] == "math-choice":
        listed = {c for o in options for c in o}
        options.extend([[c] for c in sorted(codes) if re.fullmatch(r"MATH-M [34]\d\d", c) and c not in listed])
    return options


def _allocate(requirements, completed, conditional):
    """Maximum-weight allocation across slots with shared exclusion policies.

    Prefer completed slots, then conditional slots; never reuse a course in
    the same allocation group. The seed is deliberately small and bounded.
    """
    all_codes = set(completed) | set(conditional)
    candidates = []
    for req in requirements:
        choices = []
        if not req.get("review_required"):
            opts = requirement_options(req, all_codes)
            for option in opts:
                # A201/A202 has a sequencing caveat outside the MVP evaluator.
                if option == ["CSCI-A 201", "CSCI-A 202"]:
                    continue
                if set(option) <= all_codes:
                    choices.append(frozenset(option))
        bundles = []
        for n in range(1, min(req["count"], len(choices)) + 1):
            for combo in itertools.combinations(choices, n):
                union = frozenset().union(*combo)
                if len(union) != sum(len(c) for c in combo):
                    continue
                done = sum(set(c) <= set(completed) for c in combo)
                score = (100 * done) + (10 * (n-done))
                bundles.append((score, union, done, n))
        bundles.append((0, frozenset(), 0, 0))
        candidates.append(sorted(bundles, key=lambda b: (-b[0], sorted(b[1]))))
    best_score, best, visited = -1, None, 0
    max_remaining = [0] * (len(requirements)+1)
    for i in range(len(requirements)-1, -1, -1):
        max_remaining[i] = max_remaining[i+1] + candidates[i][0][0]

    def walk(index, used, score, selected):
        nonlocal best_score, best, visited
        visited += 1
        if visited > 100000 or score + max_remaining[index] <= best_score:
            return
        if index == len(requirements):
            best_score, best = score, selected[:]
            return
        group = requirements[index].get("allocation_group")
        for bundle in candidates[index]:
            if group and used.get(group, frozenset()) & bundle[1]:
                continue
            new_used = dict(used)
            if group:
                new_used[group] = used.get(group, frozenset()) | bundle[1]
            walk(index+1, new_used, score+bundle[0], selected+[bundle])
    walk(0, {}, 0, [])
    if best is None or visited > 100000:
        raise ValueError("This course allocation needs manual review; no completion claims were made.")
    return best


def evaluate(catalog, program_id, rows):
    program = catalog.program(program_id)
    rows = validate_history(rows)
<<<<<<< HEAD
    if program.get("engine") == "pathway-v1":
        from .pathways import assess
        return assess(catalog, program, rows)
=======
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3
    completed, conditional = _maps(rows)
    allocation = _allocate(program["requirements"], completed, conditional)
    results = []
    for req, bundle in zip(program["requirements"], allocation):
        score, used, done, matched = bundle
        status = "review" if req.get("review_required") else "complete" if done >= req["count"] else "conditional" if matched >= req["count"] else "remaining"
<<<<<<< HEAD
        if status == "conditional" and all(c in completed or conditional[c]["status"] == "completed" for c in used):
            status = "provisional"
=======
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3
        results.append(dict(req, status=status, matched=sorted(used), completed_count=done, matched_count=matched, remaining_count=max(0, req["count"]-matched)))
    warnings = []
    if any(r["origin"] != "iu" for r in rows):
        warnings.append("External/AP/IB credits need equivalency review and are excluded from automatic requirement checks.")
    if any(r["status"] == "completed" and r["grade"] not in GRADES for r in rows):
        warnings.append("Completed courses with missing or non-letter grades are not confirmed for major requirements.")
    if len({canonical(r["code"]) for r in rows}) < len(rows):
        warnings.append("Repeated/equivalent courses are allocated once. Repeat-credit and GPA replacement policies still need review.")
    if any(r["code"] == "CSCI-A 202" for r in rows):
        warnings.append("The A201/A202 introductory route and its timing conditions require manual review.")
    # Display a conservative subtotal, never a certified total toward graduation.
    earned = {}
    for r in rows:
        if r["origin"] == "iu" and r["status"] == "completed" and GRADES.get(r["grade"], -1) > 0 and r["credits"]:
            key = "intro-equivalence" if canonical(r["code"]) in {"CSCI-C 200", "CSCI-C 211"} else canonical(r["code"])
            earned[key] = max(earned.get(key, 0), r["credits"])
<<<<<<< HEAD
    from .gened import assess as gened_assess
    return dict(program=program, requirements=results, complete=sum(r["status"] == "complete" for r in results), automated=sum(not r.get("review_required", False) for r in results), recorded_credit_subtotal=sum(earned.values()), warnings=warnings, readiness=history_readiness(rows), coverage="partial", graduation_verified=False, gened=gened_assess(catalog, program, rows))
=======
    return dict(program=program, requirements=results, complete=sum(r["status"] == "complete" for r in results), automated=sum(not r.get("review_required", False) for r in results), recorded_credit_subtotal=sum(earned.values()), warnings=warnings, readiness=history_readiness(rows), coverage="partial", graduation_verified=False)
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3


def term_order(term):
    match = re.fullmatch(r"(Spring|Summer|Fall) (20\d{2})", term)
    return (int(match.group(2)), {"Spring": 0, "Summer": 1, "Fall": 2}[match.group(1)]) if match else None


def eligibility(course, rows, target_term=None):
    completed, conditional = _maps(rows)
    target = term_order(target_term or "")
    if target:
        conditional = {code: row for code, row in conditional.items() if term_order(row["term"]) is None or term_order(row["term"]) < target}
    if course["prerequisites"] is None:
        return dict(status="review", reasons=["Prerequisites have not been reviewed for this course."])
    reasons, is_conditional = [], False
    for group in course["prerequisites"]:
        if any(c in completed for c in group):
            continue
        if any(c in conditional for c in group):
            is_conditional = True
<<<<<<< HEAD
            reasons.append("Requires successful completion or final grade confirmation of " + " or ".join(group) + " before enrollment.")
=======
            reasons.append("Requires successful completion of " + " or ".join(group) + " before the planned term.")
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3
        else:
            reasons.append("Missing prerequisite: " + " or ".join(group))
    if any(reason.startswith("Missing") for reason in reasons):
        status = "blocked"
    else:
        status = "conditional" if is_conditional else "eligible"
    return dict(status=status, reasons=reasons)


def recommend(catalog, program_id, rows, preferences, offerings=None):
    rows = validate_history(rows)
<<<<<<< HEAD
    if catalog.program(program_id).get("engine") == "pathway-v1":
        from .pathways import recommend as pathway_recommend
        return pathway_recommend(catalog, catalog.program(program_id), rows, preferences, offerings)
=======
>>>>>>> f3681ee483d362e308b81c099ea7c0b3b60924c3
    assessment = evaluate(catalog, program_id, rows)
    if not assessment["readiness"]["can_generate"]:
        count = assessment["readiness"]["missing_grade_count"]
        return dict(plans=[], candidates=[], blocked=[], assessment=assessment, generation_blocked=True,
                    empty_reason="{} completed course{} lack final grades. Your course list is saved, but those courses cannot be checked yet. Add their actual grades, or correct their status if they are still in progress. No grades have been assumed.".format(count, "s" if count != 1 else ""),
                    rule_version=assessment["program"]["version"])
    courses = catalog.courses(program_id)
    completed, conditional = _maps(rows)
    already = set(completed) | set(conditional)
    # A recorded pass/external award is not permission to recommend a retake.
    # Exclude it from new-course suggestions while its applicability is reviewed.
    recorded = {canonical(r["code"]) for r in rows
                if r["status"] in {"completed", "in_progress", "planned"}
                and (r["origin"] != "iu" or r["grade"] not in GRADES or GRADES[r["grade"]] >= 1.7)}
    reserved = already | recorded
    excluded = set(preferences.get("excluded", []))
    interest = preferences.get("interests", "").lower()
    min_credit, max_credit = preferences.get("min_credits", 12), preferences.get("max_credits", 15)
    offering_map = {o["code"]: o for o in (offerings or []) if o["term"] == preferences.get("term")}
    candidates, blocked = [], []
    for code, course in courses.items():
        if canonical(code) in reserved or code in excluded or (code in {"CSCI-C 200", "CSCI-C 211"} and reserved & {"CSCI-C 200", "CSCI-C 211"}):
            continue
        targets = [r for r in assessment["requirements"] if not r.get("review_required") and r["status"] not in {"complete", "conditional"} and any(code in o for o in requirement_options(r, {code}))]
        if not targets:
            continue
        check = eligibility(course, rows, preferences.get("term"))
        offering = offering_map.get(code)
        if check["status"] in {"blocked", "review"} or (offering and offering["status"] == "not_listed") or not course["credits"]:
            blocked.append(dict(course, eligibility=check, offering=offering))
            continue
        fit = sum(1 for tag in course["tags"] if tag in interest)
        unlocks = sum(any(code in g for g in (c["prerequisites"] or [])) for c in courses.values())
        score = 30 + min(unlocks, 8) + fit*6 + (4 if check["status"] == "eligible" else 0)
        candidates.append(dict(course, eligibility=check, targets=[r["title"] for r in targets], score=score, offering=offering, reason="Advances " + "; ".join(r["title"] for r in targets) + (". Matches your interests." if fit else ".")))
    candidates.sort(key=lambda c: (-c["score"], c["code"]))
    # At most 16 candidates and six courses per combination keeps this small.
    pool, plans = candidates[:16], []
    for n in range(1, min(6, len(pool))+1):
        for combo in itertools.combinations(pool, n):
            total = sum(c["credits"] for c in combo)
            if total > max_credit:
                continue
            codes = {c["code"] for c in combo}
            if {"CSCI-C 200", "CSCI-C 211"} <= codes:
                continue
            # Re-evaluate allocation: an overlapping elective cannot fill two
            # slots, nor may a plan recommend a redundant alternative.
            simulated = rows + [dict(code=c["code"], credits=c["credits"], grade="A", status="in_progress", term=preferences.get("term", ""), origin="iu") for c in combo]
            projection = evaluate(catalog, program_id, simulated)
            base_units = sum(r["matched_count"] for r in assessment["requirements"])
            units = sum(r["matched_count"] for r in projection["requirements"]) - base_units
            if units < n:
                continue
            score = units*100 + sum(c["score"] for c in combo) - (0 if total >= min_credit else 1000 + (min_credit-total)*10)
            allocated_courses = []
            for c in combo:
                assigned = [r["title"] for r in projection["requirements"] if c["code"] in r["matched"]]
                planned = dict(c, assigned_requirements=assigned)
                planned["reason"] = "Allocated to " + "; ".join(assigned) + "."
                if "Matches your interests." in c["reason"]:
                    planned["reason"] += " Matches your interests."
                allocated_courses.append(planned)
            plans.append(dict(courses=allocated_courses, credits=total, score=score, meets_credit_target=total>=min_credit))
    plans.sort(key=lambda p: (-p["score"], abs(p["credits"]-min_credit), [c["code"] for c in p["courses"]]))
    picked = []
    for p in plans:
        if not picked or {c["code"] for c in p["courses"]} != {c["code"] for c in picked[0]["courses"]}:
            p["label"] = "Recommended" if not picked else "Alternative"
            p["status"] = "draft"
            p["warnings"] = ["Course plan only: class times, seats, enrollment permissions and complete degree requirements are not verified."]
            if any(c["offering"] is None for c in p["courses"]):
                p["warnings"].append("Some target-term offerings are unknown. Check the official Schedule of Classes.")
            if any(c["eligibility"]["status"] == "conditional" for c in p["courses"]):
                p["warnings"].append("Conditional courses assume current prerequisites are completed before the target term. Verify term ordering.")
            if not p["meets_credit_target"]:
                p["warnings"].append("The reviewed candidates do not fill your credit target. Additional electives need review.")
            picked.append(p)
            if len(picked) == 2:
                break
    return dict(plans=picked, candidates=candidates, blocked=blocked, assessment=assessment, generation_blocked=False, empty_reason="No checked requirement-advancing combination is available. Review prerequisites, exclusions, and unresolved electives." if not picked else "", rule_version=assessment["program"]["version"])
