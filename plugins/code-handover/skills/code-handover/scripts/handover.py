"""Inspect and save a selected set of handover documents. CLI output is JSON."""

import argparse
from contextlib import contextmanager, ExitStack
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
from string import Template
import sys
import tempfile
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from probe import add_source_scope_flags, link_or_junction
from evidence_changes import PREFIX, SourceBlocks, capture_claims, check_note, unpack
from feature_coverage import collect_features, verify_features


MARKER = re.compile(r"<!-- code-handover generated sha256:([0-9a-f]{64}) -->\n")
NOTE = re.compile(r"(?:details/)?(?:flows/)?[a-z0-9]+(?:-[a-z0-9]+)*\.md")
DEFINITION = re.compile(r"^[ ]{0,3}\[([^\]\n]+)\]:[ \t]*(.*)$", re.M)
REFERENCE = re.compile(r"\[([^\]\n]*)\](?:\[([^\]\n]*)\])?(?!\()", re.M)
CODE = re.compile(r"^[ ]{0,3}(?P<fence>\x60{3,}|~{3,})[^\n]*\n.*?^(?P=fence)[ \t]*$|(?P<tick>\x60+)[^\n]*?(?P=tick)", re.M | re.S)
TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "references" / "templates"
TEMPLATE_NAMES = {"index", "architecture", "component", "flow"}
NARRATIVE = {"overview", "role", "outcome", "workflow", "boundaries", "data_flow", "business_map",
             "structure", "responsibilities", "first_checks", "recovery"}
FILE_TOKEN = re.compile(r"(?:[\w.-]+/)*[\w-]+\.[\w.-]+(?::\d+(?:[-–]\d+)?)?")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def note_path(output, name):
    if (not isinstance(name, str) or not NOTE.fullmatch(name)
            or re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", Path(name).stem)):
        raise ValueError(f"Invalid note name: {name}")
    path = output / name
    ancestry = [path, *(parent for parent in path.parents if parent.is_relative_to(output))]
    for part in reversed(ancestry):
        if os.path.lexists(part) and link_or_junction(part):
            raise ValueError(f"Linked output path: {part}")
    return path


def state_file(path):
    location = os.environ.get("CODE_HANDOVER_STATE_DIR")
    if location:
        root = Path(location)
    elif os.environ.get("LOCALAPPDATA"):
        root = Path(os.environ["LOCALAPPDATA"]) / "CodeHandover"
    else:
        root = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "code-handover"
    key = digest(os.path.normcase(str(path.resolve())).encode())
    return root / "notes" / f"{key}.json"


def recovery_records(path):
    try:
        data = state_file(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    return json.loads(data)


def snapshot(path):
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return {"state": "missing", "revision": None}, "", None
    rev = digest(data)
    try:
        body = data.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return {"state": "manual", "revision": rev}, "", None
    marker = MARKER.match(body)
    if marker:
        body = body[marker.end():]
        state = "generated" if digest(body.encode()) == marker[1] else "edited"
        evidence, visible = unpack(body) if state == "generated" else (None, body)
        return {"state": state, "revision": rev, "legacy": True}, visible, evidence
    records = recovery_records(path)
    checksum = digest(body.encode())
    state = "generated" if checksum in records else "edited" if records else "manual"
    return {"state": state, "revision": rev}, body, records.get(checksum)


def save_record(path, records):
    target = state_file(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as cleanup:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            staged = Path(temp.name)
            cleanup.callback(staged.unlink, missing_ok=True)
            temp.write(json.dumps(records, ensure_ascii=False).encode("utf-8"))
        os.replace(staged, target)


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


def render_document(doc, previous_body=None):
    if "template" not in doc:
        return doc["body"]
    name = doc["template"]
    if name not in TEMPLATE_NAMES or "body" in doc:
        raise ValueError("Choose a known document template and supply sections instead of body")
    template = Template((TEMPLATE_DIR / f"{name}.md").read_text(encoding="utf-8"))
    sections = doc["sections"]
    required = {match["named"] for match in template.pattern.finditer(template.template)}
    if (previous_body is not None and name == "index"
            and sections.keys() == required - {"business_map", "stack"}):
        # An unmodified older plan can be replayed. A revised index needs the new fields.
        earlier = re.sub(r"^## [^\n]+\n\n\$(business_map|stack)\n\n", "", template.template, flags=re.M)
        if Template(earlier).substitute({k: v.strip() for k, v in sections.items()}) == previous_body:
            return previous_body
    if sections.keys() != required:
        raise ValueError(f"Expected these sections for {name}: {', '.join(sorted(required))}")
    for key, value in sections.items():
        if (not isinstance(value, str) or not value.strip()
                or (key == "title" and "\n" in value)
                or re.search(r"^\s*#{1,2}\s+", CODE.sub("", value), re.M)):
            raise ValueError(f"Provide nonempty {key} without additional level-one or level-two headings")
        if key in NARRATIVE:
            words = re.split(r"[\s*,|\x60]+", value.strip())
            tokens = [word for word in words if word and word != "-"]
            if tokens and all(FILE_TOKEN.fullmatch(word) for word in tokens):
                raise ValueError(f"Explain the behavior in {key} before citing files")
    return template.substitute({key: value.strip() for key, value in sections.items()})


def file_links(body, note, output, source, *, portable=False, fragments=None):
    markdown = CODE.sub("", body)
    if portable and re.search(r"https?://|file://|(?<!\w)www\.|<\s*(?:a|img)\b", markdown, re.I):
        raise ValueError(f"Use Markdown links inside the handover folder and cite source as text: {note.name}")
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
        local = unquote(dest.path)
        if portable and (dest.netloc or dest.scheme or local.startswith(("/", "\\")) or "\\" in local):
            raise ValueError(f"Use a relative link inside the handover folder in {note.name}: {target}")
        if dest.netloc or dest.scheme or not (dest.path or dest.fragment):
            continue
        path = (note.parent / local).resolve() if local else note
        if not path.is_relative_to(output) and (portable or not path.is_relative_to(source)):
            raise ValueError(f"Link outside handover folder in {note.name}: {dest.path}")
        if portable:
            relative = path.relative_to(output)
            image_dir = relative.parts[:1] == ("assets",) or relative.parts[:2] == ("details", "assets")
            if not NOTE.fullmatch(relative.as_posix()) and not (
                    image_dir and relative.suffix.lower() in {".svg", ".png"}):
                raise ValueError(f"Link to a handover note or image in {note.name}: {dest.path}")
        result.add(path)
        if fragments is not None and dest.fragment and path.suffix == ".md":
            fragments.append((path, unquote(dest.fragment)))
    return result


def heading_ids(body):
    ids = set()
    for match in re.finditer(r"^ {0,3}#{1,6}[ \t]+(.+)$", CODE.sub(
            lambda m: "" if m["fence"] else m[0].strip("\x60"), body), re.M):
        heading = re.sub(r"[ \t]+#+[ \t]*$", "", match[1]).strip().lower()
        heading = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", heading)
        base = re.sub(r"[^\w -]", "", heading).replace(" ", "-")
        slug = base
        n = 0
        while slug in ids:
            n += 1
            slug = f"{base}-{n}"
        ids.add(slug)
    return ids


def verified_links(body, note, output, planned, headings, issues=None):
    fragments = []
    targets = file_links(body, note, output, output, portable=True, fragments=fragments)
    errors = []
    for target in sorted(targets):
        if target not in planned and not target.is_file():
            errors.append(f"Broken file link in {note.name}: {target.relative_to(output)}")
    for target, fragment in fragments:
        if target not in headings:
            if target not in planned and not target.is_file():
                continue
            target_body = planned[target] if target in planned else target.read_text(encoding="utf-8-sig")
            headings[target] = heading_ids(target_body)
        if fragment not in headings[target]:
            errors.append(f"Unknown heading in {note.name}: {target.relative_to(output)}#{fragment}")
    if issues is not None:
        issues.extend(errors)
    elif errors:
        raise ValueError("\n".join(errors))
    return targets


def validate_delivery(output):
    """Read published Markdown and assets using only the delivery directory."""
    index = note_path(output, "index.md")
    notes = [index]
    headings, images, issues = {}, set(), {}
    for path in notes:
        name = path.relative_to(output).as_posix()
        try:
            body = path.read_text(encoding="utf-8-sig")
            problems = []
            targets = verified_links(body, path, output, {}, headings, problems)
            for target in sorted(targets):
                if not target.is_file():
                    continue
                if target.suffix == ".md" and target not in notes:
                    notes.append(target)
                elif target.suffix.lower() in {".png", ".svg"}:
                    images.add(target)
            if path != index and index not in targets:
                problems.append("Missing return link to index.md")
            if problems:
                issues[name] = "\n".join(problems)
        except (ValueError, OSError) as error:
            issues[name] = str(error)
    for image in sorted(images):
        try:
            if image.suffix.lower() == ".svg":
                if ElementTree.parse(image).getroot().tag.split("}")[-1] != "svg":
                    raise ValueError("Expected an SVG root element")
            else:
                with image.open("rb") as stream:
                    if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                        raise ValueError("Invalid PNG signature")
        except (ElementTree.ParseError, OSError, ValueError) as error:
            issues[image.relative_to(output).as_posix()] = str(error)
    return {"notes_checked": [p.relative_to(output).as_posix() for p in notes],
            "images_checked": len(images), "delivery_issues": issues}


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
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
