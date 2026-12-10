"""Shared helpers for the test suite.

Import this module before any plugin script: it puts the scripts directory on ``sys.path``.
"""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins/code-handover"
SCRIPTS = PLUGIN / "skills/code-handover/scripts"
PROBE = SCRIPTS / "probe.py"
WRITER = SCRIPTS / "handover.py"
HOOK = PLUGIN / "hooks/session-start.cjs"
BENCHMARKS = REPO / "benchmarks"

for entry in (SCRIPTS, BENCHMARKS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from probe import survey  # noqa: E402
from web_links import collect_links  # noqa: E402


class WorkspaceTestCase(unittest.TestCase):
    """A temporary ``self.root`` with the handover state directory redirected into it."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        state = patch.dict("os.environ", {"CODE_HANDOVER_STATE_DIR": str(self.root / "state")})
        state.start()
        self.addCleanup(state.stop)


def make_files(root, names, content=b""):
    """Create each relative file name under ``root`` with the same bytes."""
    root = Path(root)
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return root


def run_cli(script, *args):
    """Run a plugin script and return ``(exit code, parsed JSON stdout or None, stderr)``."""
    done = subprocess.run([sys.executable, "-B", str(script), *args], capture_output=True)
    stdout = done.stdout.decode("utf-8")
    return done.returncode, json.loads(stdout) if stdout.strip() else None, done.stderr.decode("utf-8", "replace")


def run_survey(root, paths=(".",), limit=20):
    """Run the probe survey over ``paths`` and return its result object."""
    result = {"coverage": {"files_read": [], "bytes_read": 0}}
    survey(root, SimpleNamespace(paths=list(paths), name=[], exclude=[], limit=limit), result)
    return result


def collect_web_links(files, limit=100, max_files=100, **options):
    """Run web-links over an in-memory ``{relative path: source}`` mapping."""
    args = SimpleNamespace(limit=limit, max_files=max_files, **options)
    result = {"coverage": {"skipped": {}}}
    collect_links(None, args, result, lambda *_: map(Path, files),
                  lambda _, path, coverage: files[path.as_posix()].splitlines())
    return result
