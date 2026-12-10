"""Claims that cite the wrong lines are rejected when saving, with a message that says what to fix."""

import unittest

from support import WorkspaceTestCase
from evidence_changes import SourceBlocks, capture_claims


class EvidenceValidationTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        (self.root / "Rule.java").write_text("first\nlimit = 3;\nlast\n", encoding="utf-8")
        self.sources = SourceBlocks(self.root)

    def span(self, **changes):
        return {"path": "Rule.java", "line": 2, "text": "limit = 3;", **changes}

    def capture(self, **changes):
        return capture_claims({"limit": [self.span(**changes)]}, self.sources)

    def test_a_matching_excerpt_is_fingerprinted_without_storing_its_text(self):
        record = self.capture()
        (stored,) = record["claims"]["limit"]
        self.assertEqual((stored["path"], stored["line"], stored["length"]), ("Rule.java", 2, 1))
        self.assertNotIn("limit = 3;", str(record))

    def test_multi_line_excerpts_with_windows_line_endings_match(self):
        record = self.capture(line=1, text="first\r\nlimit = 3;")
        self.assertEqual(record["claims"]["limit"][0]["length"], 2)

    def test_an_excerpt_that_differs_names_what_the_file_has_there(self):
        with self.assertRaisesRegex(ValueError, r"does not match Rule.java:2; the file has 'limit = 3;'"):
            self.capture(text="limit = 5;")

    def test_a_line_past_the_end_says_how_long_the_file_is(self):
        with self.assertRaisesRegex(ValueError, "the file has only 3 lines"):
            self.capture(line=9)

    def test_spans_need_a_positive_integer_line_and_nonblank_text(self):
        for changes in ({"line": 0}, {"line": -1}, {"line": "2"}, {"line": True}, {"text": "  "}, {"text": 5}):
            with self.subTest(changes), self.assertRaisesRegex(ValueError, "positive line"):
                self.capture(**changes)

    def test_paths_must_be_source_relative_posix_paths(self):
        for path in ("", "dir" + chr(92) + "Rule.java", "./Rule.java", "a//Rule.java", 7):
            with self.subTest(path), self.assertRaisesRegex(ValueError, "source-relative POSIX path"):
                self.capture(path=path)

    def test_an_unreadable_file_reports_why(self):
        (self.root / "blob.bin").write_bytes(b"\xff\xfe\x00\x01")
        with self.assertRaisesRegex(ValueError, "Cannot read blob.bin"):
            self.capture(path="blob.bin")

    def test_a_missing_file_reports_it_instead_of_crashing(self):
        with self.assertRaisesRegex(ValueError, "Cannot read nope.java"):
            self.capture(path="nope.java")

    def test_claims_need_names_and_spans(self):
        for claims in ({}, [], {"": [self.span()]}, {"x": []}, {"x": "Rule.java"}):
            with self.subTest(claims), self.assertRaises(ValueError):
                capture_claims(claims, self.sources)


if __name__ == "__main__":
    unittest.main()
