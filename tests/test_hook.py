"""Check that the startup notice selects a completed dated handover."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import subprocess
import threading
import unittest

from support import HOOK

NODE = shutil.which("node")


def notice(output):
    return json.loads(output)["hookSpecificOutput"]["additionalContext"] if output else ""


def write_index(root, path):
    index = Path(root) / path
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text("# Handover", encoding="utf-8")


@unittest.skipUnless(NODE, "Node is required for the startup hook")
class SessionStartTests(unittest.TestCase):
    def run_hook(self, cwd, event=None):
        """Run the hook from ``cwd``; ``event`` is sent on stdin as the client would."""
        data = json.dumps(event).encode("utf-8") if event is not None else b""
        done = subprocess.run([NODE, str(HOOK)], cwd=cwd, input=data, check=True, capture_output=True, timeout=10)
        return notice(done.stdout)

    def test_dated_reports_take_priority_and_incomplete_runs_are_skipped(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "인수 시험"
            root.mkdir()
            project_group = f"{root.name}_code-handover"

            self.assertEqual(self.run_hook(root), "")
            write_index(root, "docs/code-handover/index.md")
            self.assertIn("docs/code-handover/index.md", self.run_hook(root))
            write_index(root, f"docs/{project_group}/index.md")
            self.assertIn(f"docs/{project_group}/index.md", self.run_hook(root))

            older = f"docs/{project_group}/{root.name}_20261128171231/index.md"
            newer = f"docs/{project_group}/{root.name}_20261128171232/index.md"
            write_index(root, older)
            write_index(root, newer)
            (root / f"docs/{project_group}/{root.name}_20261128171233").mkdir()
            write_index(root, f"docs/{project_group}/{root.name}_20261128171234-copy/index.md")
            write_index(root, f"docs/{project_group}/different-project_20261128171235/index.md")
            self.assertIn(newer, self.run_hook(root))

    def test_an_unexpected_file_system_error_never_disturbs_the_session(self):
        with TemporaryDirectory() as folder:
            broken = str(Path(folder).resolve() / "shop") + chr(0)
            done = subprocess.run([NODE, str(HOOK)], cwd=folder, input=json.dumps({"cwd": broken}).encode("utf-8"),
                                  capture_output=True, timeout=10)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))

    def test_session_folder_from_the_client_event_wins_over_the_process_folder(self):
        with TemporaryDirectory() as folder:
            project = Path(folder) / "shop"
            elsewhere = Path(folder) / "elsewhere"
            elsewhere.mkdir()
            write_index(project, "docs/shop_code-handover/shop_20261128171232/index.md")
            self.assertEqual(self.run_hook(elsewhere), "")
            self.assertIn("docs/shop_code-handover/shop_20261128171232/index.md",
                          self.run_hook(elsewhere, {"hook_event_name": "SessionStart", "cwd": str(project)}))
            for event in ({"cwd": "relative/path"}, {"cwd": 7}, {"source": "resume"}):
                with self.subTest(event=event):
                    self.assertEqual(self.run_hook(elsewhere, event), "")

    def test_malformed_event_falls_back_to_the_process_folder(self):
        with TemporaryDirectory() as folder:
            project = Path(folder) / "shop"
            write_index(project, "docs/code-handover/index.md")
            done = subprocess.run([NODE, str(HOOK)], cwd=project, input=b"{not json", check=True,
                                  capture_output=True, timeout=10)
            self.assertIn("docs/code-handover/index.md", notice(done.stdout))

    def test_client_that_never_closes_stdin_does_not_hang_the_hook(self):
        with TemporaryDirectory() as folder:
            project = Path(folder) / "shop"
            write_index(project, "docs/code-handover/index.md")
            hook = subprocess.Popen([NODE, str(HOOK)], cwd=project, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            watchdog = threading.Timer(10, hook.kill)  # a hung hook fails the test instead of blocking it
            watchdog.start()
            try:
                stdout = hook.stdout.read()
                self.assertEqual(hook.wait(), 0)
            finally:
                watchdog.cancel()
                hook.stdin.close()
                hook.stdout.close()
                hook.stderr.close()
            self.assertIn("docs/code-handover/index.md", notice(stdout))


if __name__ == "__main__":
    unittest.main()
