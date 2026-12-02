import json
import unittest
from unittest.mock import patch

from advising.assistant import answer, retrieve
from advising.catalog import Catalog
from advising.demo import example_state
from advising.importers import BulletinIndexParser, allowed_iu_url, parse_history


class BulletinAndImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog()

    def test_import_never_invents_grade(self):
        result = parse_history("CSCI-C 200\nMATH-M 211\nnot a course", self.catalog.courses(example_state()["program_id"]))
        self.assertEqual(len(result["courses"]), 2)
        self.assertTrue(all(r["grade"] == "" for r in result["courses"]))
        self.assertTrue(result["warnings"])

    def test_csv_and_in_progress_import(self):
        result = parse_history("code,grade,credits,status,term,origin\nCSCI-C343,,4,in_progress,Fall 2026,iu", {})
        self.assertEqual(result["courses"][0]["code"], "CSCI-C 343")
        self.assertEqual(result["courses"][0]["status"], "in_progress")

    def test_plain_text_ip_and_explicit_grade(self):
        result = parse_history("CSCI-C 343, IP, 4, Fall 2026\nCSCI-B 365, B+, 3, Spring 2026", {})
        self.assertEqual(result["courses"][0]["status"], "in_progress")
        self.assertEqual(result["courses"][1]["grade"], "B+")

    def test_csv_rejects_bad_rows_with_warning(self):
        result = parse_history("code,grade,credits\nCSCI-C 343,A,-3\nCSCI-C 200,A,4", {})
        self.assertEqual(len(result["courses"]), 1)
        self.assertTrue(result["warnings"])

    def test_discovery_preserves_school_year_and_cross_host_links(self):
        parser = BulletinIndexParser("https://bulletins.iu.edu/iub/index.html")
        parser.feed('<h3>Luddy</h3><a href="sice/2024-2025/index.shtml">2024-2025</a><h3>College</h3><a href="https://bulletin.college.indiana.edu/?bulletin_term=4268">2026-2027</a><a href="https://evil.example/">2024-2025</a>')
        self.assertEqual(len(parser.entries), 2)
        self.assertEqual(parser.entries[0]["school"], "Luddy")
        self.assertEqual(parser.entries[1]["year"], "2026-2027")
        self.assertIn("sice/2024", parser.entries[0]["url"])

    def test_allowlist_rejects_impersonation(self):
        self.assertTrue(allowed_iu_url("https://bulletin.college.indiana.edu/"))
        self.assertFalse(allowed_iu_url("https://iu.edu.evil.example/"))
        self.assertFalse(allowed_iu_url("http://bulletins.iu.edu/"))
        self.assertFalse(allowed_iu_url("https://name:pass@bulletins.iu.edu/"))
        self.assertFalse(allowed_iu_url("file:///etc/passwd"))

    def test_retrieval_scoped_to_selected_program(self):
        for pid in ("iub-cs-ds-2024-2025", "iub-cs-ds-2026-2027"):
            chunks = retrieve(self.catalog, pid, "algorithms")
            self.assertTrue(chunks)
            self.assertTrue(all(c["program_id"] == pid for c in chunks))

    def test_all_source_references_resolve(self):
        for p in self.catalog.programs.values():
            for r in p["requirements"]:
                self.assertIn(r["source_id"], self.catalog.sources)
        for c in self.catalog.data["courses"]:
            self.assertIn(c["source_id"], self.catalog.sources)

    def test_ai_outage_returns_checked_answer(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test", "OPENAI_MODEL": "test"}), patch("advising.assistant._explain", side_effect=ValueError("bad response")):
            result = answer(self.catalog, example_state(), "What requirements are left?", use_ai=True)
        self.assertEqual(result["mode"], "source-backed")
        self.assertIsNotNone(result["notice"])
        self.assertIn("not verified", result["answer"])

    def test_unsupported_question_does_not_invent_policy(self):
        result = answer(self.catalog, example_state(), "Can you approve my special graduation waiver?")
        self.assertIn("do not have a reviewed answer", result["answer"])

    def test_overlap_question_explains_allocation_limit(self):
        result = answer(self.catalog, example_state(), "Can STAT-S 350 count twice?")
        self.assertIn("cannot fill two slots", result["answer"])

    def test_code_only_import_warns_that_generation_needs_grade_evidence(self):
        result = parse_history("CSCI-C 200\nCSCI-C 212", {})
        self.assertTrue(any("2 completed courses lack final grades" in w for w in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
