"""Fingerprint reviewed source spans and locate claims that need another read."""

import base64
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re

from probe import read_text


PREFIX = "<!-- code-handover evidence-v1:"
HEADER = re.compile(re.escape(PREFIX) + r"([A-Za-z0-9+/=]+) -->\n")


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def unpack(body):
    if not body.startswith(PREFIX):
        return None, body
    match = HEADER.match(body)
    if not match:
        raise ValueError("Malformed evidence header")
    data = json.loads(base64.b64decode(match[1], validate=True).decode())
    if not isinstance(data, dict) or not isinstance(data.get("claims"), dict) or not data.get("source"):
        raise ValueError("Invalid evidence record")
    return data, body[match.end():]


class SourceBlocks:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.starts = {}
        self.coverage = {"files_read": [], "bytes_read": 0, "skipped": {}}

    def read(self, name):
        if not isinstance(name, str) or not name or "\\" in name or Path(name).as_posix() != name:
            raise ValueError(f"Expected a source-relative POSIX path: {name}")
        if name not in self.files:
            try:
                lines = read_text(self.root, Path(name), self.coverage)
            except (ValueError, OSError) as exc:
                self.coverage["skipped"][name] = str(exc)
                lines = None
            self.files[name] = lines
        return self.files[name]

    def capture(self, item):
        path, line, text = item["path"], item["line"], item["text"]
        if type(line) is not int or line < 1 or not isinstance(text, str) or not text.strip():
            raise ValueError("Each source span needs a positive line and its exact reviewed text")
        block = text.replace("\r\n", "\n").split("\n")
        lines = self.read(path)
        if lines is None:
            raise ValueError(f"Cannot read {path}: {self.coverage['skipped'].get(path, 'unreadable')}")
        if lines[line - 1:line - 1 + len(block)] != block:
            found = lines[line - 1] if line <= len(lines) else f"(the file has only {len(lines)} lines)"
            raise ValueError(f"Reviewed excerpt does not match {path}:{line}; the file has {found[:80]!r} there")
        return {"path": path, "line": line, "length": len(block), "first": fingerprint(block[0]),
                "sha256": fingerprint("\n".join(block))}

    def compare(self, span):
        path, line, length = span["path"], span["line"], span["length"]
        lines = self.read(path)
        if lines is None:
            return {"status": "unavailable"}
        def same(offset):
            block = lines[offset:offset + length]
            return len(block) == length and fingerprint("\n".join(block)) == span["sha256"]
        if same(line - 1):
            return {"status": "unchanged"}
        if path not in self.starts:
            offsets = defaultdict(list)
            for n, value in enumerate(lines):
                offsets[fingerprint(value)].append(n)
            self.starts[path] = offsets
        positions = [i + 1 for i in self.starts[path].get(span["first"], ()) if same(i)]
        if len(positions) == 1:
            return {"status": "moved", "current_line": positions[0]}
        return {"status": "ambiguous" if positions else "changed"}


def source_ref(root, note):
    """Describe the source root relative to a note so a committed record is portable."""
    try:
        return {"source_rel": Path(os.path.relpath(root, note.parent)).as_posix()}
    except ValueError:  # another drive on Windows
        return {"source": str(root)}


def record_root(record, note):
    if "source_rel" in record:
        return (note.parent / record["source_rel"]).resolve()
    return Path(record["source"])


def capture_claims(claims, sources, note=None):
    if not isinstance(claims, dict) or not claims:
        raise ValueError("claims must map business statements to nonempty lists of source spans")
    captured = {}
    for claim, spans in claims.items():
        if not claim.strip() or not isinstance(spans, list) or not spans:
            raise ValueError("Each tracked claim needs a name and at least one source span")
        captured[claim] = [sources.capture(item) for item in spans]
    source = source_ref(sources.root, note) if note is not None else {"source": str(sources.root)}
    return {**source, "claims": captured}


def valid_record(record):
    """A committed record is untrusted input: reject anything that is not the shape `save` writes."""
    if not isinstance(record, dict) or not isinstance(record.get("claims"), dict):
        return False
    if not isinstance(record.get("source_rel", record.get("source")), str):
        return False
    for spans in record["claims"].values():
        if not isinstance(spans, list):
            return False
        for span in spans:
            if not (isinstance(span, dict) and isinstance(span.get("path"), str)
                    and all(type(span.get(key)) is int and span[key] > 0 for key in ("line", "length"))
                    and all(isinstance(span.get(key), str) for key in ("sha256", "first"))):
                return False
    return True


def check_note(name, record, sources, result, note):
    if record is None:
        result["note_issues"][name] = "untracked"
        return
    if not valid_record(record):
        raise ValueError(f"Invalid evidence record for {name}")
    if record_root(record, note) != sources.root:
        result["note_issues"][name] = "different_source_root"
        return
    for claim, spans in record["claims"].items():
        changes = []
        for span in spans:
            observation = sources.compare(span)
            if observation["status"] != "unchanged":
                changes.append({"path": span["path"], "line": span["line"], "length": span["length"], **observation})
        if changes:
            result["review"].append({"note": name, "claim": claim, "evidence": changes})
        else:
            result["unchanged_claims"] += 1
