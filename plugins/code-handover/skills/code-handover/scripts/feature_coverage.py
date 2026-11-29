"""Check source registrations against source-reviewed statements in a handover."""

from html.parser import HTMLParser
import re

from evidence_changes import SourceBlocks, capture_claims
from java_evidence import PAGE_SUFFIXES
from nuxt_requests import NUXT_CONFIG, fields, literal
from probe import feature_entry_kind, is_test_path, source_files
from source_lex import CLIENT_FILES, MARKUP_COMMENT, SCRIPT_BLOCK, blank, client_views
from web_links import facts


LOCAL_URL = re.compile(r"/(?!/)[\w./~%:@*?=&+#{}\[\]()-]*")
NUXT_EXPORT = re.compile(r"\bexport\s+default\s+defineNuxtConfig\s*\(\s*\{")
PROPERTY = re.compile(r'''\s*("[^"\n]+"|'[^'\n]+'|[A-Za-z_]\w*)\s*:\s*''')
STYLE = re.compile(r"<style\b[^>]*>[\s\S]*?(?:</style\s*>|\Z)", re.I)
JS_MENU = re.compile(r'''\bpath\s*:\s*("[^"\n]+"|'[^'\n]+')(?=\s*[,}])''')
JSX_PATH = r'''("[^"\n]+"|'[^'\n]+')'''
REACT_ROUTE = re.compile(r"<Route\b[^<>]*?\s+path\s*=\s*(?:" + JSX_PATH + r"|\{\s*" + JSX_PATH + r"\s*\})")
REACT_ROUTER_IMPORT = re.compile(r'''\bfrom\s+(['"])react-router(?:-dom)?\1''')
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+)$", re.M)
HIDDEN_MARKDOWN = re.compile(
    r"^ {0,3}(?P<marker>(?P<char>\x60|~)(?P=char){2,})(?!(?P=char))[^\n]*\n"
    r".*?(?:^ {0,3}(?P=marker)(?P=char)*[ \t]*$|\Z)"
    r"|<!--.*?(?:-->|\Z)|(?P<inline>\x60+)[^\n]*?(?P=inline)",
    re.M | re.S,
)
LIST_ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
MANUAL = re.compile(r"manual:[\w./-]+")


def local_url(value):
    return isinstance(value, str) and LOCAL_URL.fullmatch(value)


def row(path, line, kind, entry, **details):
    key = entry
    if conditions := details.get("conditions"):
        key += " [" + ", ".join(f"{name}={value}" for name, value in sorted(conditions.items())) + "]"
    return {"id": f"{path}#{kind}:{key}", "path": path, "line": line,
            "kind": kind, "entry": entry, **details}


def properties(source, code, opening):
    spans, end = fields(code, opening)
    entries = {}
    literal_object = end is not None
    for start, stop in spans:
        if not source[start:stop].strip():
            continue
        match = PROPERTY.match(source, start, stop)
        if not match:
            literal_object = False
            continue
        key = literal(match[1]) or match[1]
        if key in entries:
            literal_object = False
        entries[key] = (match.start(1), match.end(), source[match.end():stop].strip())
    return entries, literal_object


def nuxt_redirects(path, source, code):
    export = NUXT_EXPORT.search(code)
    if not export:
        return
    config, fixed_config = properties(source, code, export.end() - 1)
    route_rules = config.get("routeRules")
    if not route_rules or code[route_rules[1]] != "{":
        return
    rules, fixed_rules = properties(source, code, route_rules[1])
    for url, (offset, start, _) in rules.items():
        if not local_url(url) or code[start] != "{":
            continue
        rule, fixed_rule = properties(source, code, start)
        redirect = rule.get("redirect")
        if not redirect:
            continue
        details = {}
        if fixed_config and fixed_rules and fixed_rule and code[redirect[1]] == "{":
            settings, fixed_redirect = properties(source, code, redirect[1])
            target = literal(settings.get("to", (0, 0, ""))[2])
            status = settings.get("statusCode", (0, 0, ""))[2]
            if fixed_redirect and local_url(target) and re.fullmatch(r"30[12378]", status):
                details = {"destination": target, "status_code": int(status),
                           "expected_row": f"| `{url}` | `{target}` | {status} |"}
        yield row(path, code.count("\n", 0, offset) + 1, "redirect", url, **details)


class TemplateFeatures(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.features = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        line = self.getpos()[0]
        if tag in {"a", "nuxtlink", "nuxt-link", "routerlink", "router-link"}:
            target = attrs.get("to") or attrs.get("href") or literal(attrs.get(":to") or "")
            if local_url(target):
                self.features.append(row(self.path, line, "navigation", target))
        if tag == "form" and local_url(attrs.get("action")):
            method = (attrs.get("method") or "get").upper()
            if method in {"GET", "POST"}:
                self.features.append(row(self.path, line, "form", f"{method} {attrs['action']}"))
        guards = {key: value for key, value in attrs.items()
                  if key in {":disabled", "disabled", "v-bind:disabled", "v-if", "v-else-if", "v-show"}}
        for key, value in attrs.items():
            if not value or not (key.startswith(("@", "v-on:"))
                                 or key in {"onclick", "onchange", "oninput", "onsubmit"}):
                continue
            binding = " ".join(value.split())
            if binding:
                self.features.append(row(self.path, line, "action", f"{key} {binding}",
                                         binding=binding, conditions=guards))


def source_features(path, kind, lines):
    name, suffix = path.as_posix(), path.suffix.lower()
    body = "\n".join(lines)
    if suffix in PAGE_SUFFIXES | {".vue"}:
        parser = TemplateFeatures(name)
        for pattern in (MARKUP_COMMENT, SCRIPT_BLOCK, STYLE):
            body = pattern.sub(lambda match: blank(match[0]), body)
        parser.feed(body)
        parser.close()
        yield from parser.features
        return
    if suffix in CLIENT_FILES:
        source, code = client_views(body)
        if NUXT_CONFIG.fullmatch(path.name):
            yield from nuxt_redirects(name, source, code)
        if kind == "web_shell" and ("menu" in path.stem.lower() or "navigation" in path.stem.lower()):
            for match in JS_MENU.finditer(source):
                target = literal(match[1])
                if not code[match.start()].isspace() and local_url(target):
                    yield row(name, code.count("\n", 0, match.start()) + 1, "navigation", target)
        if suffix in {".tsx", ".jsx"} and any(not code[m.start()].isspace()
                                              for m in REACT_ROUTER_IMPORT.finditer(source)):
            for match in REACT_ROUTE.finditer(source):
                target = literal(match[1] or match[2])
                if code[match.start()] == "<" and local_url(target):
                    yield row(name, code.count("\n", 0, match.start()) + 1, "route", target)
    if kind in {"server_handler", "runtime_registration", "web_registration"}:
        for line, role, entry in facts(path, lines):
            if role == "handler" and entry is not None:
                yield row(name, line, "route", entry)


def collect_features(root, args):
    sources = SourceBlocks(root)
    discovered = {}
    listed = 0
    for path in source_files(root, args):
        listed += 1
        if is_test_path(path):
            continue
        suffix = path.suffix.lower()
        kind = feature_entry_kind(path)
        if (suffix not in PAGE_SUFFIXES | CLIENT_FILES | {".vue"}
                and not (suffix == ".java" and kind == "server_handler")):
            continue
        lines = sources.read(path.as_posix())
        if lines is not None:
            for feature in source_features(path, kind, lines):
                discovered.setdefault(feature["id"], feature)
    sources.coverage["paths_listed"] = listed
    return {"features": list(discovered.values()), "coverage": sources.coverage}, sources


def normalize(text):
    return " ".join(text.split())


def visible_statements(body, section):
    # Match in source order so an example inside a fence cannot hide later prose.
    visible = HIDDEN_MARKDOWN.sub(lambda match: match[0] if match["inline"] else blank(match[0]), body)
    headings = list(HEADING.finditer(visible))
    matches = [i for i, match in enumerate(headings) if re.sub(r"[ \t]+#+[ \t]*$", "", match[2]).strip() == section]
    if len(matches) != 1:
        raise ValueError(f"Expected one Markdown heading named {section!r}")
    index = matches[0]
    start = headings[index]
    end = next((match.start() for match in headings[index + 1:] if len(match[1]) <= len(start[1])), len(visible))
    statements = set()
    for line in visible[start.end():end].splitlines():
        if line.startswith(("    ", "\t")):
            continue
        value = normalize(line)
        statements.add(value)
        statements.add(LIST_ITEM.sub("", value))
        if value.startswith("|") and value.endswith("|"):
            statements.update(normalize(cell) for cell in re.split(r"(?<!\\)\|", value[1:-1]))
    return statements


def registration_evidence(record, feature, sources):
    spans = capture_claims({"feature": record.get("evidence")}, sources)["claims"]["feature"]
    if feature and not any(span["path"] == feature["path"] and span["line"] <= feature["line"]
                           < span["line"] + span["length"] for span in spans):
        raise ValueError(f"Include the registration at {feature['path']}:{feature['line']} in evidence")


def required_text(record, feature, sources):
    row_text = feature.get("expected_row") if feature else None
    if row_text:
        return row_text
    statement = record.get("statement")
    if not isinstance(statement, str) or not statement.strip() or len(statement.splitlines()) != 1:
        raise ValueError("Give the source-reviewed statement as one complete line or table cell")
    registration_evidence(record, feature, sources)
    return statement


def verify_features(features, records, sources, get_note):
    if not isinstance(records, dict):
        raise ValueError("Expected a JSON object keyed by discovered feature id or manual:<name>")
    by_id = {feature["id"]: feature for feature in features}
    missing = sorted(by_id.keys() - records.keys())
    invalid, unverified = {}, {}
    checked, supporting, sections = [], [], {}
    for key, record in records.items():
        feature = by_id.get(key)
        try:
            if feature is None and not MANUAL.fullmatch(key):
                raise ValueError("No such feature in the current scope")
            if not isinstance(record, dict):
                raise ValueError("Expected an object")
            status = record.get("status")
            if status in ("unverified", "supporting"):
                reason = record.get("reason")
                if not isinstance(reason, str) or not reason.strip():
                    raise ValueError("Give the reason for this status")
                if status == "unverified":
                    unverified[key] = reason
                elif feature and feature["kind"] in {"action", "navigation"}:
                    registration_evidence(record, feature, sources)
                    supporting.append(key)
                else:
                    raise ValueError("Only supporting controls and links can use this status")
                continue
            if status != "documented":
                raise ValueError("Use documented, unverified or supporting")
            note, section = record["note"], record["section"]
            if not isinstance(note, str) or not isinstance(section, str) or not section.strip():
                raise ValueError("Give the output-relative note path and heading text")
            place = (note, section)
            if place not in sections:
                sections[place] = visible_statements(get_note(note), section)
            expected = required_text(record, feature, sources)
            if normalize(expected) not in sections[place]:
                raise ValueError(f"Expected statement is missing at {note} / {section}: {expected}")
            if feature and feature.get("expected_row"):
                prefix = f"| `{feature['entry']}` |"
                if sum(line.startswith(prefix) for line in sections[place]) > 1:
                    raise ValueError(f"Conflicting redirect rows at {note} / {section}")
            checked.append(key)
        except (AttributeError, KeyError, OSError, TypeError, ValueError) as error:
            invalid[key] = str(error)
    skipped = sorted(sources.coverage["skipped"])
    return {"checked": checked, "supporting": supporting, "unverified": unverified, "missing": missing,
            "invalid": invalid, "skipped": skipped,
            "complete": bool(checked) and not (missing or invalid or unverified or skipped)}
