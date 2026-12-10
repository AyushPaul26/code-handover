"""Score two runs of the same request side by side: with the skill and without it.

    python benchmarks/ab_compare.py --root <source> --with <run folder> --without <run folder> [--key key.json]

Both folders are scored by the same answer key and the same checks as ``score_handover_docs.py``.
Run each side in a fresh session with the same request, model and starting source (see
``methodology.md``), then pass the two output folders here. Chat-only runs cannot be scored.
"""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from score_handover_docs import checked_inputs, score  # noqa: E402

ROWS = (
    ("passed", "passes every check"),
    ("required", "required facts found"),
    ("forbidden_violations", "forbidden conclusions"),
    ("citations", "citations"),
    ("citations_invalid", "invalid citations"),
    ("delivery_issues", "delivery issues"),
    ("tracked_claims", "claims tracked for staleness"),
)


def cell(result, key):
    summary = result["summary"]
    if key == "passed":
        return "yes" if result["passed"] else "no"
    if key == "required":
        return f"{summary['required_met']}/{summary['required_total']}"
    return str(summary[key])


def compare(root, with_skill, without_skill, key):
    return {"with": score(with_skill, root, key), "without": score(without_skill, root, key)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--with", dest="with_skill", required=True, type=Path)
    parser.add_argument("--without", dest="without_skill", required=True, type=Path)
    parser.add_argument("--key", type=Path, default=HERE / "answer-keys/web-orders.json")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    key = checked_inputs(parser, args.root.resolve(), args.key, args.with_skill.resolve(), args.without_skill.resolve())
    result = compare(args.root.resolve(), args.with_skill.resolve(), args.without_skill.resolve(), key)
    sys.stdout.reconfigure(encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f"{'':32}{'with skill':>14}{'without':>14}")
    for name, label in ROWS:
        print(f"{label:32}{cell(result['with'], name):>14}{cell(result['without'], name):>14}")
    print()
    for side in ("with", "without"):
        for fact, found in result[side]["required"].items():
            if not found:
                print(f"missing ({side}): {fact}")
        for item in result[side]["invalid_citations"]:
            print(f"bad citation ({side}): {item['note']} {item['citation']} ({item['reason']})")
    print("\nOne run per side is an anecdote. Repeat and report the spread before drawing conclusions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
