"""Line coverage of the plugin scripts with only the standard library.

    python tests/coverage_report.py [--min PERCENT] [--missing FILE ...]

Runs the whole test suite, including the command-line tools it starts as child processes, and reports the
lines of ``plugins/code-handover/skills/code-handover/scripts`` that no test executed. It uses
``sys.monitoring``, so it needs Python 3.12 or later; on older versions it says so and exits 0.
With ``--min`` it exits 1 when total coverage falls below that percentage.
"""

import argparse
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "plugins/code-handover/skills/code-handover/scripts"

# Loaded in every Python process the tests start. It records executed lines of the scripts and writes them at exit.
SITECUSTOMIZE = '''
import atexit, json, os, sys

target = os.environ.get("COVERAGE_DIR")
if target and hasattr(sys, "monitoring"):
    root = os.path.normcase(os.environ["COVERAGE_ROOT"])
    monitoring = sys.monitoring
    tool = monitoring.COVERAGE_ID
    monitoring.use_tool_id(tool, "stdlib-coverage")
    seen = {}

    def on_line(code, line):
        name = os.path.normcase(code.co_filename)
        if name.startswith(root):
            seen.setdefault(name, set()).add(line)
        return monitoring.DISABLE

    monitoring.register_callback(tool, monitoring.events.LINE, on_line)
    monitoring.set_events(tool, monitoring.events.LINE)

    def dump():
        with open(os.path.join(target, str(os.getpid()) + ".json"), "w") as out:
            json.dump({name: sorted(lines) for name, lines in seen.items()}, out)

    atexit.register(dump)
'''


def executable_lines(path):
    code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
    lines, pending = set(), [code]
    while pending:
        current = pending.pop()
        lines.update(line for _, _, line in current.co_lines() if line)
        pending.extend(const for const in current.co_consts if hasattr(const, "co_lines"))
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):  # the `if __name__ == "__main__"` guard only runs in a real invocation
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare) \
                and getattr(node.test.left, "id", "") == "__name__":
            lines -= set(range(node.lineno, node.end_lineno + 1))
    return lines, tree


def owner(tree, line):
    functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
                 and node.lineno <= line <= node.end_lineno]
    return min(functions, key=lambda node: node.end_lineno - node.lineno).name if functions else "<module>"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--min", type=float, help="Fail when total coverage is below this percentage")
    parser.add_argument("--missing", nargs="*", default=[], metavar="FILE",
                        help="Script file names whose unexecuted lines are listed by function")
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        print("Coverage needs Python 3.12 or later (sys.monitoring); skipping.")
        return 0
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        (scratch / "hook").mkdir()
        (scratch / "out").mkdir()
        (scratch / "hook/sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
        env = {**os.environ, "COVERAGE_DIR": str(scratch / "out"), "COVERAGE_ROOT": str(SCRIPTS),
               "PYTHONPATH": os.pathsep.join(filter(None, [str(scratch / "hook"), os.environ.get("PYTHONPATH")]))}
        run = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=REPO, env=env)
        if run.returncode:
            print("The test suite failed; no coverage report.")
            return run.returncode
        executed = {}
        for record in (scratch / "out").glob("*.json"):
            for name, lines in json.loads(record.read_text(encoding="utf-8")).items():
                executed.setdefault(name, set()).update(lines)
    total = hit_total = 0
    rows, details = [], {}
    for path in sorted(SCRIPTS.glob("*.py")):
        lines, tree = executable_lines(path)
        hit = executed.get(os.path.normcase(str(path)), set()) & lines
        total, hit_total = total + len(lines), hit_total + len(hit)
        rows.append((100 * len(hit) / max(1, len(lines)), path.name, len(lines), len(lines) - len(hit)))
        by_function = {}
        for line in sorted(lines - hit):
            by_function.setdefault(owner(tree, line), []).append(line)
        details[path.name] = by_function
    percent = 100 * hit_total / max(1, total)
    for value, name, count, missed in sorted(rows):
        print(f"{value:5.1f}%  {name:24} lines={count:4} missed={missed}")
    print(f"\nTOTAL {percent:.1f}% ({hit_total}/{total} lines)")
    for name in args.missing:
        for function, lines in sorted(details.get(name, {}).items(), key=lambda item: -len(item[1])):
            print(f"  {name}:{function}: {len(lines)} not executed, e.g. lines {lines[:10]}")
    if args.min is not None and percent < args.min:
        print(f"Coverage {percent:.1f}% is below the required {args.min:.1f}%.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
