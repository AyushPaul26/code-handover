"""The probe commands a skill run calls first: search, read, web-trace, unused-java."""

import unittest

from support import PROBE, WorkspaceTestCase, make_files, run_cli

ORDER = (
    "package a;\n\n// OrderCanceled is published after cancel\n@RestController\nclass Order {\n"
    '    @PostMapping("/orders/{id}/cancel")\n'
    "    void cancel(long id) { publish(new OrderCanceled(id)); }\n\n"
    "    private void publish(Object e) {}\n    private void neverCalled() {}\n}\n")
PAGE = '<form action="/orders/1/cancel" method="post"><button>cancel</button></form>\n<script src="app.js"></script>\n'
SCRIPT = 'fetch("/orders/1/cancel", { method: "POST" });\nlocalStorage.setItem("last", "1");\n'


class ProbeCommandTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        for name, text in {"src/main/Order.java": ORDER, "web/index.html": PAGE, "web/app.js": SCRIPT}.items():
            make_files(self.root, [name], text.encode())

    def probe(self, *args):
        return run_cli(PROBE, "--root", str(self.root), *args)

    def lines_of(self, report):
        return [(match["path"], match["line"]) for match in report["matches"]]


class SearchTests(ProbeCommandTests):
    def test_matching_ignores_case_and_reports_each_line_once_with_the_terms_that_hit(self):
        code, report, _ = self.probe("search", "ordercanceled", ".", "--also", "NEVERCALLED")
        self.assertEqual(code, 0)
        self.assertEqual(self.lines_of(report), [("src/main/Order.java", 3), ("src/main/Order.java", 7),
                                                 ("src/main/Order.java", 10)])
        self.assertEqual(report["matches"][2]["terms"], ["NEVERCALLED"])
        self.assertEqual(report["terms"], ["ordercanceled", "NEVERCALLED"])
        self.assertEqual(report["coverage"]["files_read"], ["src/main/Order.java", "web/app.js", "web/index.html"])

    def test_ignore_comments_drops_the_commented_mention_and_reports_unsupported_files(self):
        _, plain, _ = self.probe("search", "OrderCanceled", ".")
        _, filtered, _ = self.probe("search", "OrderCanceled", ".", "--ignore-comments")
        self.assertEqual(self.lines_of(plain), [("src/main/Order.java", 3), ("src/main/Order.java", 7)])
        self.assertEqual(self.lines_of(filtered), [("src/main/Order.java", 7)])
        self.assertIn("comment filtering supports", filtered["coverage"]["skipped"]["web/index.html"])

    def test_limits_stop_the_scan_and_say_why(self):
        _, capped, _ = self.probe("search", "cancel", ".", "--limit", "2")
        self.assertEqual(len(capped["matches"]), 2)
        self.assertEqual(capped["coverage"]["stopped_at"], "match limit")
        _, few, _ = self.probe("search", "cancel", ".", "--max-files", "1")
        self.assertEqual(few["coverage"]["files_read"], ["src/main/Order.java"])
        self.assertEqual(few["coverage"]["stopped_at"], "file limit")

    def test_name_filter_exclusion_and_blank_literal(self):
        _, named, _ = self.probe("search", "cancel", ".", "--name", "*.js")
        self.assertEqual({path for path, _ in self.lines_of(named)}, {"web/app.js"})
        _, excluded, _ = self.probe("search", "cancel", ".", "--exclude", "web")
        self.assertEqual({path for path, _ in self.lines_of(excluded)}, {"src/main/Order.java"})
        code, blank, _ = self.probe("search", "  ", ".")
        self.assertEqual(code, 1)
        self.assertIn("nonempty", blank["error"])

    def test_a_missing_scope_is_an_error_not_an_empty_result(self):
        code, report, _ = self.probe("search", "x", "nope")
        self.assertEqual(code, 1)
        self.assertIn("No such file or directory below the source root: nope", report["error"])


class ReadTests(ProbeCommandTests):
    def test_inclusive_numbered_range_and_default_window(self):
        code, report, _ = self.probe("read", "src/main/Order.java", "--start", "5", "--end", "7")
        self.assertEqual(code, 0)
        self.assertEqual([(row["line"], row["text"].strip()[:9]) for row in report["lines"]],
                         [(5, "class Ord"), (6, '@PostMapp'), (7, "void canc")])
        self.assertEqual(report["requested_lines"], [5, 7])
        _, whole, _ = self.probe("read", "web/app.js")
        self.assertEqual(len(whole["lines"]), 2)

    def test_range_past_the_end_is_short_and_oversized_or_unsafe_requests_fail(self):
        _, tail, _ = self.probe("read", "web/app.js", "--start", "2", "--end", "50")
        self.assertEqual([row["line"] for row in tail["lines"]], [2])
        for args, text in ((("web/app.js", "--start", "1", "--end", "300"), "up to 200 lines"),
                           (("../outside.txt",), "Invalid source-relative path"),
                           (("web",), "regular source file"),
                           (("web/missing.js",), "No such file or directory")):
            code, report, _ = self.probe("read", *args)
            self.assertEqual(code, 1, args)
            self.assertIn(text, report["error"])


class TraceTests(ProbeCommandTests):
    def test_web_trace_and_its_java_alias_find_requests_views_and_storage(self):
        _, trace, _ = self.probe("web-trace", "src", "web")
        _, alias, _ = self.probe("java-trace", "src", "web")
        found = {(hint["path"], hint["kind"]) for hint in trace["hints"]}
        self.assertLessEqual({("src/main/Order.java", "request"), ("web/app.js", "client_request"),
                              ("web/app.js", "browser_storage"), ("web/index.html", "view")}, found)
        self.assertEqual(trace["hints"], alias["hints"])
        self.assertEqual((trace["action"], alias["action"]), ("web-trace", "java-trace"))

    def test_hint_limit_is_reported(self):
        _, capped, _ = self.probe("web-trace", "src", "web", "--limit", "1")
        self.assertEqual(len(capped["hints"]), 1)
        self.assertEqual(capped["coverage"]["stopped_at"], "hint limit")


class UnusedJavaTests(ProbeCommandTests):
    def test_only_the_unreferenced_private_method_is_a_candidate(self):
        code, report, _ = self.probe("unused-java", "src")
        self.assertEqual(code, 0)
        self.assertEqual([(c["symbol"], c["line"], c["status"]) for c in report["candidates"]],
                         [("neverCalled", 10, "no_in_file_reference")])

    def test_non_java_scopes_yield_nothing_and_limits_apply(self):
        _, none, _ = self.probe("unused-java", "web")
        self.assertEqual(none["candidates"], [])
        _, capped, _ = self.probe("unused-java", "src", "--limit", "1")
        self.assertEqual(len(capped["candidates"]), 1)


if __name__ == "__main__":
    unittest.main()
