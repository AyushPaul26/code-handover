"""Inspect and save a selected set of handover documents. CLI output is JSON."""

import argparse
from contextlib import contextmanager, ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import unquote, urlsplit

from probe import link_or_junction
from evidence_changes import PREFIX, SourceBlocks, check_note, pack, unpack


MARKER = re.compile(r"<!-- code-handover generated sha256:([0-9a-f]{64}) -->\n")
NOTE = re.compile(r"(?:flows/)?[a-z0-9]+(?:-[a-z0-9]+)*\.md")
DEFINITION = re.compile(r"^[ ]{0,3}\[([^\]\n]+)\]:[ \t]*(.*)$", re.M)
REFERENCE = re.compile(r"\[([^\]\n]*)\](?:\[([^\]\n]*)\])?(?!\()", re.M)
CODE = re.compile(r"^[ ]{0,3}(?P<fence>\x60{3,}|~{3,})[^\n]*\n.*?^(?P=fence)[ \t]*$|(?P<tick>\x60+)[^\n]*?(?P=tick)", re.M | re.S)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def note_path(output, name):
    if (not isinstance(name, str) or not NOTE.fullmatch(name)
            or re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", Path(name).stem)):
        raise ValueError(f"Invalid note name: {name}")
    path = output / name
    for part in (output, path.parent, path):
        if os.path.lexists(part) and link_or_junction(part):
            raise ValueError(f"Linked output path: {part}")
    return path


def snapshot(path):
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return {"state": "missing", "revision": None}, ""
    rev = digest(data)
    try:
        body = data.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return {"state": "manual", "revision": rev}, ""
    marker = MARKER.match(body)
    state = "manual"
    if marker:
        body = body[marker.end():]
        state = "generated" if digest(body.encode()) == marker[1] else "edited"
    return {"state": state, "revision": rev}, body


def destination(text):
    text = text.lstrip()
    if text.startswith("<"):
        end = text.find(">")
        if end < 0:
            raise ValueError("Unclosed Markdown link destination")
        return text[1:end]
    depth = 0
    chars = []
    for char in text:
        if char.isspace() or (char == ")" and not depth):
            break
        depth += (char == "(") - (char == ")")
        chars.append(char)
    if depth:
        raise ValueError("Unbalanced parentheses in Markdown link")
    return "".join(chars)


def file_links(body, note, output, source):
    markdown = CODE.sub("", body)
    definitions = {m[1].casefold(): m[2] for m in DEFINITION.finditer(markdown)}
    markdown = DEFINITION.sub("", markdown)
    targets = [destination(markdown[m.end():]) for m in re.finditer(r"\]\(", markdown)]
    for match in REFERENCE.finditer(markdown):
        label = (match[2] or match[1]).casefold()
        if label in definitions:
            targets.append(destination(definitions[label]))
        elif match[2] is not None:
            raise ValueError(f"Unknown link reference in {note.name}: {label}")
    result = set()
    for target in targets:
        dest = urlsplit(target)
        if dest.netloc or dest.scheme or not dest.path:
            continue
        path = (note.parent / unquote(dest.path)).resolve()
        if not (path.is_relative_to(output) or path.is_relative_to(source)):
            raise ValueError(f"Link outside output and source in {note.name}: {dest.path}")
        result.add(path)
    return result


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
        state, old_body = snapshot(path)
        originals[path] = state
        if name == "index.md":
            old_index = old_body
        body = doc["body"].replace("\r\n", "\n")
        if MARKER.match(body) or body.startswith(PREFIX):
            raise ValueError(f"Pass only the Markdown body for {name}")
        if state["state"] == "generated" and old_body.startswith(PREFIX):
            prior, visible = unpack(old_body)
            if Path(prior["source"]) != source and name not in replace:
                conflicts[name] = dict(state, reason="different_source_root")
                continue
        if "claims" in doc:
            body = pack(body, doc["claims"], sources)
        elif old_body.startswith(PREFIX) and state["state"] == "generated":
            if body != visible or Path(prior["source"]) != source:
                raise ValueError(f"Supply reviewed claims when updating tracked note: {name}")
            body = old_body
        bodies[path] = body
        if state["state"] == "generated" and body == old_body:
            continue
        if state["revision"] != doc.get("previous") or (
                state["state"] in {"manual", "edited"} and name not in replace):
            conflicts[name] = state
            continue
        header = f"<!-- code-handover generated sha256:{digest(body.encode())} -->\n"
        payloads[path] = (header + body).encode()
    if conflicts:
        raise SaveError(conflicts=conflicts, written=[])

    index = output / "index.md"
    links = {path: file_links(body, path, output, source) for path, body in bodies.items()}
    lost = {path for path in file_links(old_index, index, output, source)
            if path.is_relative_to(output) and path.suffix.lower() == ".md" and path.is_file()}
    missing = (lost | (bodies.keys() - {index})) - links[index]
    if missing:
        raise ValueError("Merged index must retain note links: " + ", ".join(map(str, sorted(missing))))
    for path, targets in links.items():
        for target in targets:
            if target not in bodies and not target.is_file():
                raise ValueError(f"Broken file link in {path.name}: {target}")

    ordered = sorted(payloads, key=lambda path: (path == index, path))
    written = []
    try:
        with ExitStack() as cleanup:
            staged = {}
            for target in ordered:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".handover-", delete=False) as temp:
                    staged[target] = Path(temp.name)
                    cleanup.callback(staged[target].unlink, missing_ok=True)
                    temp.write(payloads[target])
            for target in originals:
                note_path(output, target.relative_to(output).as_posix())
                if snapshot(target)[0] != originals[target]:
                    raise ValueError(f"Changed during preparation: {target}")
            for target in ordered:
                name = target.relative_to(output).as_posix()
                note_path(output, name)
                if originals[target]["state"] == "missing":
                    # Publish exclusively so a newly created manual file wins the race.
                    publish_new(staged[target], target)
                elif snapshot(target)[0] == originals[target]:
                    os.replace(staged[target], target)
                else:
                    raise ValueError(f"Changed before publication: {name}")
                written.append(name)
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
        state, body = snapshot(path)
        if state["state"] != "generated":
            result["note_issues"][name] = state["state"]
            continue
        record, visible = unpack(body)
        check_note(name, record, sources, result)
        if name == "index.md" and not notes and result["note_issues"].get(name) != "different_source_root":
            for link in sorted(file_links(visible, path, output, source)):
                if link.is_relative_to(output):
                    child = link.relative_to(output).as_posix()
                    if NOTE.fullmatch(child) and child not in selected:
                        selected.append(child)
    result["notes_checked"] = selected
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    inspect = actions.add_parser("inspect")
    inspect.add_argument("notes", nargs="+")
    write = actions.add_parser("save")
    write.add_argument("--root", required=True, type=Path)
    write.add_argument("--plan", type=Path, help="UTF-8 JSON file (default: stdin)")
    write.add_argument("--replace", action="append", default=[])
    check_cmd = actions.add_parser("check", help="Find tracked claims requiring review")
    check_cmd.add_argument("--root", required=True, type=Path)
    check_cmd.add_argument("notes", nargs="*", help="Defaults to the index and its linked notes")
    args = parser.parse_args()
    output = args.output.absolute()
    try:
        note_path(output, "index.md")
        output = output.resolve()
        if args.action == "inspect":
            result = {name: snapshot(note_path(output, name))[0] for name in args.notes}
        else:
            if not args.root.is_dir():
                raise ValueError("Expected an existing source root")
            if args.action == "check":
                result = check(output, args.root.resolve(), args.notes)
            else:
                data = args.plan.read_bytes() if args.plan else sys.stdin.buffer.read()
                result = save(output, args.root.resolve(), json.loads(data.decode("utf-8-sig")), args.replace)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        result = error.report if isinstance(error, SaveError) else {"error": str(error)}
        status = 1
    else:
        status = 0
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
