"""Legacy Korean sources saved as CP949 (EUC-KR) are read, reported, and tracked like UTF-8 ones."""

import unittest

from support import PROBE, WRITER, WorkspaceTestCase, run_cli
from handover import check, save
from probe import decode_source

JAVA = ('package a;\n// 주문 취소 처리\n@RestController\nclass OrderController {\n'
        '    @PostMapping("/orders/cancel")\n    void cancel() { /* 재고 복원 */ }\n}\n')


class DecodeTests(unittest.TestCase):
    def test_utf8_is_unchanged_and_bom_is_dropped(self):
        self.assertEqual(decode_source("가나다".encode("utf-8")), ("가나다", None))
        self.assertEqual(decode_source(b"\xef\xbb\xbfabc"), ("abc", None))

    def test_cp949_with_hangul_is_accepted_and_labelled(self):
        self.assertEqual(decode_source("주문 취소".encode("cp949")), ("주문 취소", "cp949"))

    def test_western_legacy_and_garbage_are_not_guessed(self):
        self.assertEqual(decode_source("café crème".encode("latin-1")), (None, None))
        self.assertEqual(decode_source(b"\xff\xfe\xfd garbage"), (None, None))


class CP949PipelineTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        (self.root / "legacy").mkdir()
        (self.root / "legacy/OrderController.java").write_bytes(JAVA.encode("cp949"))
        (self.root / "legacy/Ok.java").write_text("class Ok {}\n", encoding="utf-8")
        (self.root / "legacy/Cafe.java").write_bytes("// café\nclass Cafe {}\n".encode("latin-1"))

    def test_search_reads_the_file_and_names_its_encoding(self):
        code, report, _ = run_cli(PROBE, "--root", str(self.root), "search", "재고 복원", "legacy")
        self.assertEqual(code, 0)
        self.assertEqual([(m["path"], m["line"]) for m in report["matches"]], [("legacy/OrderController.java", 6)])
        self.assertEqual(report["coverage"]["encodings"], {"legacy/OrderController.java": "cp949"})
        self.assertEqual(list(report["coverage"]["skipped"]), ["legacy/Cafe.java"])
        self.assertIn("CP949", report["coverage"]["skipped"]["legacy/Cafe.java"])

    def test_features_lists_the_route_in_the_cp949_controller(self):
        code, report, _ = run_cli(WRITER, "features", "--root", str(self.root), "legacy")
        self.assertEqual(code, 0)
        self.assertIn("POST /orders/cancel", [f["entry"] for f in report["features"]])

    def test_claims_in_a_cp949_file_are_saved_and_flag_a_later_edit(self):
        out = self.root / "docs"
        text = "    void cancel() { /* 재고 복원 */ }"
        plan = {"documents": {
            "index.md": {"body": "[흐름](flows/cancel.md)"},
            "flows/cancel.md": {"body": "취소는 재고를 복원한다.", "claims": {
                "재고 복원": [{"path": "legacy/OrderController.java", "line": 6, "text": text}]}}}}
        save(out, self.root, plan)
        self.assertEqual(check(out, self.root, ["flows/cancel.md"])["unchanged_claims"], 1)
        (self.root / "legacy/OrderController.java").write_bytes(
            JAVA.replace("재고 복원", "재고 차감").encode("cp949"))
        change, = check(out, self.root, ["flows/cancel.md"])["review"]
        self.assertEqual((change["claim"], change["evidence"][0]["status"]), ("재고 복원", "changed"))


if __name__ == "__main__":
    unittest.main()
