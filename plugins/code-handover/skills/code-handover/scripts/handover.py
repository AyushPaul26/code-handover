"""Inspect and save a selected set of handover documents. CLI output is JSON."""

import argparse
from contextlib import contextmanager, ExitStack
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys
import tempfile

from probe import add_source_scope_flags
from document_render import render_document
from evidence_changes import PREFIX, SourceBlocks, capture_claims, check_note
from feature_coverage import collect_features, verify_features
from jsonout import dump_json
from markdown_links import NOTE, file_links, note_path, validate_delivery, verified_links
from note_state import MARKER, digest, recovery_records, save_record, snapshot


class SaveError(ValueError):
    def __init__(self, **report):
        super().__init__("Document save stopped")
        self.report = report


@contextmanager
def writer_lock(output):
    # An OS lock is released on process exit. Keep its inode stable across writers.
    name = "code-handover-" + digest(os.path.normcase(str(output)).encode()) + ".lock"
    with (Path(tempfile.gettempdir()) / name).open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def save(output, source, plan, replace=()):
    docs = plan["documents"]
    if not isinstance(docs, dict) or "index.md" not in docs:
        raise ValueError("Include the merged index.md in documents")
    if set(replace) - docs.keys():
        raise ValueError("--replace must name a planned document")
    with writer_lock(output):
        return save_locked(output, source, docs, set(replace))


def publish_new(staged, target):
    if os.name == "nt":
        os.rename(staged, target)  # Windows rename fails if the destination exists.
    else:
        os.link(staged, target)


def save_locked(output, source, docs, replace):
    originals, bodies, payloads, conflicts = {}, {}, {}, {}
    sources = SourceBlocks(source)
    old_index = ""
    for name, doc in docs.items():
        path = note_path(output, name)
        state, old_body, prior = snapshot(path)
        originals[path] = state
        if name == "index.md":
            old_index = old_body
        if "template" in doc:
            kind_path = name.removeprefix("details/")
            if name == "index.md":
                expected = "index"
            elif kind_path == "architecture.md":
                expected = "architecture"
            else:
                expected = "flow" if kind_path.startswith("flows/") else "component"
            if doc["template"] != expected:
                raise ValueError(f"Use the {expected} template for {name}")
        body = render_document(doc, old_body if state["state"] == "generated" else None).replace("\r\n", "\n")
        if "template" in doc and name != "index.md":
            index = output / "index.md"
            if index not in file_links(body, path, output, source, portable=True):
                back = os.path.relpath(index, path.parent).replace(os.sep, "/")
                body = body.rstrip() + f"\n\n[인수인계 첫 장으로]({back})\n"
        if MARKER.match(body) or body.startswith(PREFIX):
            raise ValueError(f"Pass only the Markdown body for {name}")
        if state["state"] == "generated" and prior is not None:
            if Path(prior["source"]) != source and name not in replace:
                conflicts[name] = dict(state, reason="different_source_root")
                continue
        if "claims" in doc:
            evidence = capture_claims(doc["claims"], sources)
        elif prior is not None and state["state"] == "generated":
            if body != old_body or Path(prior["source"]) != source:
                raise ValueError(f"Supply reviewed claims when updating tracked note: {name}")
            evidence = prior
        else:
            evidence = None
        bodies[path] = body
        same_document = state["state"] == "generated" and not state.get("legacy") and body == old_body
        if same_document and evidence == prior:
            continue
        if state["revision"] != doc.get("previous") or (
                state["state"] in {"manual", "edited"} and name not in replace):
            conflicts[name] = state
            continue
        data = body.encode()
        records = {}
        if state["state"] == "generated" and not state.get("legacy"):
            records[digest(old_body.encode())] = prior
        records[digest(data)] = evidence
        payloads[path] = (None if same_document else data, records)
    if conflicts:
        raise SaveError(conflicts=conflicts, written=[])

    index = output / "index.md"
    headings = {}
    links = {path: verified_links(body, path, output, bodies, headings) for path, body in bodies.items()}
    lost = {path for path in file_links(old_index, index, output, source)
            if path != index and path.is_relative_to(output) and path.suffix.lower() == ".md" and path.is_file()}
    missing = (lost | (bodies.keys() - {index})) - links[index]
    if missing:
        raise ValueError("Merged index must retain note links: " + ", ".join(map(str, sorted(missing))))

    ordered = sorted(payloads, key=lambda path: (path == index, path))
    written = []
    try:
        with ExitStack() as cleanup:
            staged = {}
            for target in ordered:
                data, _ = payloads[target]
                if data is None:
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".handover-", delete=False) as temp:
                    staged[target] = Path(temp.name)
                    cleanup.callback(staged[target].unlink, missing_ok=True)
                    temp.write(data)
            for target in originals:
                note_path(output, target.relative_to(output).as_posix())
                if snapshot(target)[0] != originals[target]:
                    raise ValueError(f"Changed during preparation: {target}")
            for target in ordered:
                name = target.relative_to(output).as_posix()
                note_path(output, name)
                if snapshot(target)[0] != originals[target]:
                    raise ValueError(f"Changed before publication: {name}")
                data, records = payloads[target]
                # Keep the previous revision recognizable if Markdown publishing is interrupted.
                previous = recovery_records(target)
                save_record(target, records)
                try:
                    if target not in staged:
                        continue
                    if originals[target]["state"] == "missing":
                        # Publish exclusively so a newly created manual file wins the race.
                        publish_new(staged[target], target)
                    else:
                        if digest(target.read_bytes()) != originals[target]["revision"]:
                            raise OSError(f"Changed before publication: {name}")
                        os.replace(staged[target], target)
                except OSError:
                    save_record(target, previous)
                    raise
                written.append(name)
                if len(records) > 1:
                    checksum = digest(data)
                    save_record(target, {checksum: records[checksum]})
    except (ValueError, OSError) as error:
        raise SaveError(error=str(error), written=written, pending=[
            path.relative_to(output).as_posix() for path in ordered if path.relative_to(output).as_posix() not in written
        ]) from error
    return {"written": written, "unchanged": [name for name in docs if name not in written],
            "coverage": sources.coverage}


def check(output, source, notes):
    sources = SourceBlocks(source)
    result = {"review": [], "note_issues": {}, "unchanged_claims": 0, "coverage": sources.coverage}
    selected = list(dict.fromkeys(notes or ["index.md"]))
    for name in selected:
        path = note_path(output, name)
        state, body, record = snapshot(path)
        if state["state"] != "generated":
            result["note_issues"][name] = state["state"]
            continue
        check_note(name, record, sources, result)
        if name == "index.md" and not notes and result["note_issues"].get(name) != "different_source_root":
            for link in sorted(file_links(body, path, output, source)):
                if link.is_relative_to(output):
                    child = link.relative_to(output).as_posix()
                    if NOTE.fullmatch(child) and child not in selected:
                        selected.append(child)
    result["notes_checked"] = selected
    return result


def destination_paths(source, parent=None, *, now=None):
    """Resolve a dated handover directory without writing it."""
    if not source.name:
        raise ValueError("Use an explicit --output when the source root has no directory name")
    project = source.name
    group_name = f"{project}_code-handover"
    container = (source / parent).resolve() if parent is not None else source / "docs"
    group = container if os.path.normcase(container.name) == os.path.normcase(group_name) else container / group_name

    started = (now or datetime.now()).astimezone()
    timestamp = started.strftime("%Y%m%d%H%M%S")
    run = group / f"{project}_{timestamp}"
    if os.path.lexists(run):
        raise ValueError(f"Handover directory already exists. Reuse it for the same run or resolve a new timestamp: {run}")
    return {"output": str(run), "run_dir": str(run), "started_at": started.isoformat(timespec="seconds")}


def feature_coverage(source, args):
    result = review_features(source, args)
    if args.kind:
        kept = [feature for feature in result["features"] if feature["kind"] in args.kind]
        result["summary"]["omitted_by_kind_filter"] = len(result["features"]) - len(kept)
        result["features"] = kept
    return result


def review_features(source, args):
    result, sources = collect_features(source, args)
    if args.review is None:
        return result
    output = args.output.absolute()
    note_path(output, "index.md")
    output = output.resolve()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))["documents"] if args.plan else {}
    bodies = {}

    def read_note(name):
        path = note_path(output, name)
        if name not in bodies:
            doc = plan.get(name)
            if doc is None:
                bodies[name] = path.read_text(encoding="utf-8-sig")
            else:
                previous_body = path.read_text(encoding="utf-8-sig") if path.is_file() else None
                bodies[name] = render_document(doc, previous_body)
        return bodies[name]

    index = output / "index.md"
    linked = file_links(read_note("index.md"), index, output, source, portable=True) | {index}

    def get_note(name):
        path = note_path(output, name)
        if path not in linked:
            raise ValueError(f"Note is not linked from index.md: {name}")
        return read_note(name)

    records = json.loads(args.review.read_text(encoding="utf-8-sig"))
    result["feature_review"] = verify_features(result["features"], records, sources, get_note)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    locate = actions.add_parser("destination", help="Suggest a dated handover directory")
    locate.add_argument("--root", required=True, type=Path)
    locate.add_argument("--parent", type=Path, help="Parent directory or existing project handover folder")
    # Older callers used --snapshot to request what is now the default.
    locate.add_argument("--snapshot", action="store_true", help=argparse.SUPPRESS)
    inspect = actions.add_parser("inspect")
    actions.add_parser("validate", help="Check links, headings, return navigation and images in a delivery")
    inspect.add_argument("notes", nargs="+")
    write = actions.add_parser("save")
    write.add_argument("--root", required=True, type=Path)
    write.add_argument("--plan", type=Path, help="UTF-8 JSON file (default: stdin)")
    write.add_argument("--replace", action="append", default=[])
    check_cmd = actions.add_parser("check", help="Find tracked claims requiring review")
    check_cmd.add_argument("--root", required=True, type=Path)
    check_cmd.add_argument("notes", nargs="*", help="Defaults to the index and its linked notes")
    features_cmd = actions.add_parser("features", help="Find registrations and check them against handover text")
    features_cmd.add_argument("--root", required=True, type=Path)
    features_cmd.add_argument("paths", nargs="+")
    features_cmd.add_argument("--review", type=Path, help="Source-reviewed JSON keyed by feature id")
    features_cmd.add_argument("--plan", type=Path, help="Draft JSON to check before saving")
    features_cmd.add_argument("--kind", action="append", choices=["route", "form", "navigation", "action", "redirect"],
                              help="List only these kinds (repeatable). The review still covers every feature; "
                                   "summary.omitted_by_kind_filter counts the rest")
    add_source_scope_flags(features_cmd)
    args = parser.parse_args()
    if args.action == "destination":
        if args.output is not None:
            parser.error("destination uses --parent. Use --output for an exact document path.")
    elif args.action == "features":
        if args.review is not None and args.output is None:
            parser.error("features --review requires --output")
        if args.plan is not None and args.review is None:
            parser.error("features --plan requires --review")
    elif args.output is None:
        parser.error("--output is required for inspect, save, validate and check")
    try:
        if hasattr(args, "root") and not args.root.is_dir():
            raise ValueError("Expected an existing source root")
        if args.action == "destination":
            result = destination_paths(args.root.resolve(), args.parent)
        elif args.action == "features":
            result = feature_coverage(args.root.resolve(), args)
        else:
            output = args.output.absolute()
            note_path(output, "index.md")
            output = output.resolve()
            if args.action == "inspect":
                result = {name: snapshot(note_path(output, name))[0] for name in args.notes}
            elif args.action == "validate":
                result = validate_delivery(output)
            elif args.action == "check":
                result = check(output, args.root.resolve(), args.notes)
            else:
                data = args.plan.read_bytes() if args.plan else sys.stdin.buffer.read()
                result = save(output, args.root.resolve(), json.loads(data.decode("utf-8-sig")), args.replace)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        result = error.report if isinstance(error, SaveError) else {"error": str(error)}
        status = 1
    else:
        status = int(bool(result.get("delivery_issues")) or not result.get("feature_review", {}).get("complete", True))
    sys.stdout.reconfigure(encoding="utf-8")
    print(dump_json(result))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
