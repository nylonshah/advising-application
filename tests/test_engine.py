import copy
import unittest

from advising.catalog import Catalog
from advising.demo import example_state
from advising.engine import canonical, eligibility, evaluate, normalize_code, recommend, validate_history


def course(code, grade="A", status="completed", origin="iu", credits=3):
    return dict(code=code, grade=grade, status=status, origin=origin, credits=credits, term="Fall 2026")


class AcademicRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog()
        cls.current = "iub-cs-ds-2026-2027"
        cls.old = "iub-cs-ds-2024-2025"

    def requirement(self, pid, rows, name):
        return next(r for r in evaluate(self.catalog, pid, rows)["requirements"] if r["id"] == name)

    def test_code_normalization(self):
        self.assertEqual(normalize_code(" csci c343 "), "CSCI-C 343")
        self.assertEqual(canonical("CSCI-H 343"), "CSCI-C 343")

    def test_unknown_bulletin_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(self.catalog, "iub-cs-ds-2025-2026", [])

    def test_b405_differs_by_bulletin(self):
        rows = [course("CSCI-B 405")]
        self.assertEqual(self.requirement(self.current, rows, "algorithms")["status"], "complete")
        self.assertEqual(self.requirement(self.old, rows, "algorithms")["status"], "remaining")

    def test_withdrawal_failure_missing_grade_do_not_complete(self):
        for row in [course("CSCI-C 343", status="withdrawn"), course("CSCI-C 343", grade="F"), course("CSCI-C 343", grade=""), course("CSCI-C 343", grade="P")]:
            with self.subTest(row=row):
                self.assertEqual(self.requirement(self.current, [row], "structures")["status"], "remaining")

    def test_grade_minimum(self):
        self.assertEqual(self.requirement(self.current, [course("CSCI-C 343", grade="D+")], "structures")["status"], "remaining")
        self.assertEqual(self.requirement(self.current, [course("CSCI-C 343", grade="C-")], "structures")["status"], "complete")

    def test_honors_equivalence(self):
        self.assertEqual(self.requirement(self.current, [course("CSCI-H 343")], "structures")["status"], "complete")

    def test_transfer_is_unresolved(self):
        self.assertEqual(self.requirement(self.current, [course("CSCI-C 343", origin="transfer")], "structures")["status"], "remaining")

    def test_current_course_conditional_not_completed(self):
        result = self.requirement(self.current, [course("CSCI-C 343", grade="", status="in_progress")], "structures")
        self.assertEqual(result["status"], "conditional")
        self.assertEqual(result["completed_count"], 0)

    def test_no_reuse_between_specialization_slots(self):
        result = evaluate(self.catalog, self.current, [course("CSCI-B 365")])
        slots = [r for r in result["requirements"] if r["id"] in {"mining-ml", "ds-elective"}]
        self.assertEqual(sum(r["status"] == "complete" for r in slots), 1)

    def test_global_allocation_avoids_greedy_failure(self):
        result = evaluate(self.catalog, self.current, [course("CSCI-B 365"), course("CSCI-B 351")])
        slots = [r for r in result["requirements"] if r["id"] in {"mining-ml", "ds-elective"}]
        self.assertTrue(all(r["status"] == "complete" for r in slots))

    def test_stats_cannot_fill_math_and_specialization(self):
        result = evaluate(self.catalog, self.current, [course("STAT-S 350"), course("MATH-M 212")])
        matches = [r for r in result["requirements"] if "STAT-S 350" in r["matched"]]
        self.assertEqual(len(matches), 1)

    def test_generic_upper_math_matches(self):
        result = self.requirement(self.current, [course("MATH-M 413"), course("MATH-M 414")], "math-choice")
        self.assertEqual(result["status"], "complete")

    def test_repeats_not_allocated_twice(self):
        result = self.requirement(self.current, [course("MATH-M 212"), course("MATH-M 212")], "math-choice")
        self.assertEqual(result["completed_count"], 1)

    def test_unknown_credit_not_assumed(self):
        row = course("MATH-M 211", credits=None)
        result = evaluate(self.catalog, self.current, [row])
        self.assertEqual(result["recorded_credit_subtotal"], 0)
        self.assertFalse(result["graduation_verified"])

    def test_and_or_prerequisites(self):
        b461 = self.catalog.courses(self.current)["CSCI-B 461"]
        self.assertEqual(eligibility(b461, [course("CSCI-C 241")])["status"], "blocked")
        self.assertEqual(eligibility(b461, [course("CSCI-C 241"), course("CSCI-C 343")])["status"], "eligible")
        self.assertEqual(eligibility(b461, [course("CSCI-C 241"), course("CSCI-A 310")])["status"], "eligible")

    def test_conditional_prerequisite(self):
        b405 = self.catalog.courses(self.current)["CSCI-B 405"]
        self.assertEqual(eligibility(b405, [course("CSCI-C 343", status="in_progress", grade="")])["status"], "conditional")

    def test_unreviewed_prerequisite_not_eligible(self):
        stats = self.catalog.courses(self.current)["STAT-S 350"]
        self.assertEqual(eligibility(stats, [])["status"], "review")

    def test_same_or_later_term_prerequisite_not_assumed_complete(self):
        b405 = self.catalog.courses(self.current)["CSCI-B 405"]
        row = course("CSCI-C 343", status="in_progress", grade="")
        row["term"] = "Spring 2027"
        self.assertEqual(eligibility(b405, [row], "Spring 2027")["status"], "blocked")
        self.assertEqual(eligibility(b405, [row], "Fall 2027")["status"], "conditional")

    def test_validation_rejects_invalid_values(self):
        for row in [course("CSCI-C 343", credits=float("nan")), course("CSCI-C 343", credits=-3), course("bad code"), course("CSCI-C 343", grade="great")]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                validate_history([row])

    def test_plans_obey_credit_bounds_and_no_duplicate_options(self):
        state = example_state()
        result = recommend(self.catalog, state["program_id"], state["courses"], state["preferences"])
        self.assertEqual(len(result["plans"]), 2)
        for plan in result["plans"]:
            self.assertLessEqual(plan["credits"], state["preferences"]["max_credits"])
            codes = [c["code"] for c in plan["courses"]]
            self.assertEqual(len(set(codes)), len(codes))
            self.assertFalse({"CSCI-B 403", "CSCI-B 405"} <= set(codes))
            self.assertTrue(all(c["eligibility"]["status"] in {"eligible", "conditional"} for c in plan["courses"]))

    def test_exclusions_and_known_unavailable_courses(self):
        state = example_state()
        state["preferences"]["excluded"] = ["CSCI-B 455"]
        offers = [dict(code="CSCI-B 365", term="Spring 2027", status="not_listed")]
        result = recommend(self.catalog, state["program_id"], state["courses"], state["preferences"], offers)
        self.assertTrue(all(c["code"] not in {"CSCI-B 455", "CSCI-B 365"} for c in result["candidates"]))

    def test_impossible_credit_target_is_not_silently_met(self):
        state = example_state()
        state["preferences"]["min_credits"] = state["preferences"]["max_credits"] = 1
        result = recommend(self.catalog, state["program_id"], state["courses"], state["preferences"])
        self.assertFalse(result["plans"])

    def test_partial_assessment_never_certifies_graduation(self):
        result = evaluate(self.catalog, self.current, [])
        self.assertEqual(result["coverage"], "partial")
        self.assertFalse(result["graduation_verified"])
        self.assertEqual(sum(r["status"] == "review" for r in result["requirements"]), 3)

    def test_missing_grades_pause_generation_instead_of_recommending_taken_courses(self):
        state = example_state()
        for row in state["courses"]:
            row["grade"] = ""
            row["status"] = "completed"
        result = recommend(self.catalog, self.current, state["courses"], state["preferences"])
        self.assertTrue(result["generation_blocked"])
        self.assertEqual(result["assessment"]["readiness"]["missing_grade_count"], 7)
        self.assertFalse(result["plans"])
        self.assertFalse(result["candidates"])

    def test_correcting_grades_restores_generation(self):
        state = example_state()
        result = recommend(self.catalog, self.current, state["courses"], state["preferences"])
        self.assertTrue(result["assessment"]["readiness"]["can_generate"])
        self.assertTrue(result["plans"])

    def test_recorded_external_or_pass_credit_is_not_a_new_course_suggestion(self):
        state = example_state()
        state["courses"].extend([course("CSCI-B 365", origin="transfer"), course("CSCI-B 351", grade="P")])
        result = recommend(self.catalog, self.current, state["courses"], state["preferences"])
        self.assertFalse({"CSCI-B 365", "CSCI-B 351"} & {c["code"] for c in result["candidates"]})

    def test_planned_courses_not_recommended_as_new(self):
        state = example_state()
        state["courses"].append(course("CSCI-B 455", grade="", status="planned"))
        result = recommend(self.catalog, self.current, state["courses"], state["preferences"])
        self.assertNotIn("CSCI-B 455", {c["code"] for c in result["candidates"]})

    def test_plan_reasons_name_actual_allocations(self):
        state = example_state()
        result = recommend(self.catalog, self.current, state["courses"], state["preferences"])
        for plan in result["plans"]:
            for row in plan["courses"]:
                self.assertEqual(len(row["assigned_requirements"]), 1)
                self.assertIn(row["assigned_requirements"][0], row["reason"])
