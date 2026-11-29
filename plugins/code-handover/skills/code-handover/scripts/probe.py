"""Collect source paths and line evidence for a local code handover."""

import argparse
from collections import defaultdict
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import re
import stat
import sys

from web_links import collect_links
from source_lex import uncomment_lines
from unused_java import private_method_hints
from java_evidence import CLIENT_SUFFIXES, PAGE_SUFFIXES, SOURCE_SUFFIXES, hints


EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", ".gradle", ".nuxt", ".next", ".output", ".venv",
    "__pycache__", "node_modules", "vendor",
    ".idea", "playwright-report", "test-results",
}
OUTPUT_DIRS = {"build", "dist", "target", "coverage"}
SOURCE_DIRS = {"src", "pages", "components"}
SECRET_SUFFIXES = {".key", ".pem", ".p12", ".pfx", ".jks", ".tfstate", ".kdbx"}
JAVA_BUILD_NAMES = {"pom.xml", "settings.gradle", "settings.gradle.kts", "build.gradle", "build.gradle.kts", "gradle.properties"}
MANIFEST_NAMES = JAVA_BUILD_NAMES | {
    "package.json", "pnpm-workspace.yaml", "pyproject.toml", "requirements.txt",
    "go.mod", "go.work", "cargo.toml", "gemfile", "composer.json",
}
DEPLOYMENT_NAMES = {
    "compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml",
    "web.xml", "serverless.yml", "serverless.yaml",
}
ENTRY_WORDS = {
    "api", "controller", "controllers", "consumer", "consumers", "handler",
    "handlers", "job", "jobs", "listener", "listeners", "route", "routes",
    "router", "routers", "subscriber", "subscribers",
}
MAX_TEXT_BYTES = 2 * 1024 * 1024
MAX_LINE_CHARS = 300


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Expected a positive integer.")
    return number


def is_manifest(path):
    return path.name.lower() in MANIFEST_NAMES or path.suffix.lower() in {".sln", ".csproj", ".fsproj"}


def excluded(root, path):
    name = path.name.lower()
    if (name in EXCLUDED_DIRS or name.startswith(".env") or name == ".jqwik-database"
            or path.suffix.lower() in SECRET_SUFFIXES | {".log"}):
        return True
    if name not in OUTPUT_DIRS:
        return False
    parents = tuple(path.relative_to(root).parents)
    for index, parent in enumerate(parents):
        if parent.name.lower() in SOURCE_DIRS:
            # A nested manifest starts a new module inside the outer source tree.
            return any(
                is_manifest(entry) and not link_or_junction(entry) and entry.is_file()
                for directory in parents[:index + 1]
                for entry in (root / directory).iterdir()
            )
    return True


def link_or_junction(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def source_path(root, name):
    relative = Path(name)
    if relative.anchor or ".." in relative.parts:
        raise ValueError(f"Invalid source-relative path: {name}")
    path = root
    for part in relative.parts:
        path /= part
        if excluded(root, path):
            raise ValueError(f"Invalid source-relative path: {name}")
        if link_or_junction(path):
            raise ValueError(f"Source path crosses a link or reparse point: {name}")
    return path


def walk_files(root, path, omitted):
    def fail(error):
        raise error

    for current, dirs, files in os.walk(path, onerror=fail):
        directory = Path(current)
        dirs[:] = sorted(
            name for name in dirs
            if directory / name not in omitted
            and not excluded(root, directory / name)
            and not link_or_junction(directory / name)
        )
        for name in sorted(files):
            candidate = directory / name
            if not excluded(root, candidate) and not link_or_junction(candidate) and candidate.is_file():
                yield candidate


def source_files(root, args):
    scopes = [source_path(root, name) for name in args.paths]
    omitted = [Path(name) for name in args.exclude]
    if any(path.anchor or not path.parts or ".." in path.parts for path in omitted):
        raise ValueError("--exclude requires a source-relative path below the root.")
    omitted = {root / path for path in omitted}
    seen = set()
    for scope in scopes:
        if omitted.intersection((scope, *scope.parents)):
            continue
        if not scope.is_dir() and not scope.is_file():
            raise ValueError(f"Expected a file or directory: {scope}")
        candidates = walk_files(root, scope, omitted) if scope.is_dir() else (scope,)
        for path in candidates:
            relative = path.relative_to(root)
            if relative in seen or path in omitted:
                continue
            seen.add(relative)
            if not args.name or any(fnmatchcase(path.name, pattern) for pattern in args.name):
                yield relative


def path_words(text):
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    return set(re.findall(r"[a-z]+", spaced.lower()))


def java_roles(path, words, stem_words):
    name = path.name.lower()
    suffix = path.suffix.lower()
    if name in JAVA_BUILD_NAMES or name == "module-info.java":
        yield "java_build"
    if suffix in PAGE_SUFFIXES:
        yield "java_view"
    if suffix in CLIENT_SUFFIXES:
        yield "web_client"
    if name == "web.xml" or name.endswith("-servlet.xml"):
        yield "java_web_config"
    if name in {"persistence.xml", "orm.xml"} or (
        suffix == ".xml" and words & {"mapper", "mappers", "mybatis", "ibatis"}
    ):
        yield "java_persistence"
    if suffix != ".java" or words & {"test", "tests", "spec", "specs"}:
        return
    if stem_words & {"application", "bootstrap"} or path.stem.lower() == "main":
        yield "java_bootstrap"
    if words & {"controller", "controllers", "servlet", "servlets", "resource", "resources"}:
        yield "java_request"
    if words & {"repository", "repositories", "mapper", "mappers", "dao", "entity", "entities"}:
        yield "java_persistence"
    if words & {"consumer", "consumers", "listener", "listeners", "job", "jobs", "scheduler"}:
        yield "java_event_or_job"


def candidate_roles(path):
    name = path.name.lower()
    words = path_words(path.as_posix())
    stem_words = path_words(path.stem)
    manifest = is_manifest(path)
    if manifest:
        yield "manifest"
    if (manifest or name in {
        "gradle-wrapper.properties", "maven-wrapper.properties", "libs.versions.toml",
        "gradle.lockfile", "toolchains.xml", ".java-version", ".tool-versions", ".sdkmanrc",
        ".nvmrc", ".node-version", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
        ".python-version", "uv.lock", "poetry.lock", ".ruby-version", "gemfile.lock",
        "composer.lock", "cargo.lock", "rust-toolchain.toml", "global.json", "directory.build.props",
        "directory.packages.props", "packages.lock.json",
    } or name.startswith("dockerfile") or name in {"jenkinsfile", ".gitlab-ci.yml"}
            or (path.parts[:2] == (".github", "workflows") and path.suffix.lower() in {".yaml", ".yml"})):
        yield "stack_sources"
    if name in {"index.html", "index.htm", "index.xhtml", "default.html", "default.htm"}:
        yield "web_entry"
    if name in DEPLOYMENT_NAMES or name.startswith("dockerfile"):
        yield "deployment"
    entry_suffixes = CLIENT_SUFFIXES | {".java", ".kt", ".py", ".rb", ".go", ".rs", ".cs", ".php"}
    if path.suffix.lower() in entry_suffixes and (
        stem_words & ENTRY_WORDS or path.stem.lower() in {"main", "app", "application", "program", "server"}
    ):
        yield "entry_point"
    if path.suffix.lower() == ".sql" or words & {"migration", "migrations", "schema", "schemas"}:
        yield "data"
    if words & {"test", "tests", "spec", "specs"}:
        yield "test"
    yield from java_roles(path, words, stem_words)


def survey(root, args, result):
    roles = defaultdict(lambda: {"count": 0, "paths": []})
    directories = defaultdict(int)
    components = defaultdict(lambda: defaultdict(list))
    weak_entries = defaultdict(list)
    scope_children = {Path(name): set() for name in args.paths}
    coverage = result["coverage"]
    coverage["paths_listed"] = 0
    sample_paths = result["sample_paths"] = []
    for relative in source_files(root, args):
        coverage["paths_listed"] += 1
        if len(sample_paths) < args.limit:
            sample_paths.append(relative.as_posix())
        directories[relative.parts[0] if len(relative.parts) > 1 else "."] += 1
        for parent in relative.parents:
            if parent in scope_children:
                parts = relative.relative_to(parent).parts
                if len(parts) > 1:
                    scope_children[parent].add((parent / parts[0]).as_posix())
        if (relative.suffix.lower() in {".html", ".htm", ".xhtml", ".jsp", ".asp", ".aspx", ".php"}
                or (relative.stem.lower() in {"main", "app", "server", "program"}
                    and relative.suffix.lower() in CLIENT_SUFFIXES | {".py", ".go", ".rs", ".cs", ".rb"})):
            samples = weak_entries[relative.parent]
            if len(samples) < 3:
                samples.append(relative.as_posix())
        for role in candidate_roles(relative):
            group = roles[role]
            group["count"] += 1
            if len(group["paths"]) < args.limit:
                group["paths"].append(relative.as_posix())
            if role == "manifest":
                components[relative.parent]["manifests"].append(relative.as_posix())
            elif role == "web_entry":
                components[relative.parent]["web_entries"].append(relative.as_posix())
    result["directories"] = dict(sorted(directories.items(), key=lambda item: (-item[1], item[0]))[:args.limit])
    result["directory_count"] = len(directories)
    # Keep every sibling visible even when representative file samples are capped.
    result["scope_children"] = {path.as_posix(): sorted(children) for path, children in scope_children.items()}
    declared = set(components)
    for directory, paths in weak_entries.items():
        if directory in declared or any(p.parts and p in declared for p in directory.parents):
            continue
        components[directory]["entry_hints"] = paths
    project_roots = sorted(components, key=lambda path: (len(path.parts), path.as_posix()))
    result["project_candidate_count"] = len(project_roots)
    result["project_candidates"] = [
        {"directory": path.as_posix(), **{kind: sorted(files) for kind, files in components[path].items()}}
        for path in project_roots[:args.limit]
    ]
    result["candidates"] = dict(roles)


def is_test_path(path):
    stem = path.stem.lower()
    directories = {part.lower() for part in path.parts[:-1]}
    return (bool({"test", "tests", "__tests__", "spec", "specs"} & directories)
            or stem.endswith((".test", ".spec")) or stem.startswith("test_"))


def feature_entry_kind(path):
    """Find conventional entry files. Registration and behavior still need a source read."""
    if is_test_path(path):
        return None
    suffix = path.suffix.lower()
    stem = path.stem.lower()
    stem_words = path_words(path.stem)
    directories = tuple(part.lower() for part in path.parts[:-1])
    if suffix in PAGE_SUFFIXES | {".php", ".asp", ".aspx", ".cshtml"}:
        return "view_template"
    if suffix in CLIENT_SUFFIXES:
        if "pages" in directories:
            after_pages = directories[directories.index("pages") + 1:]
            if after_pages[:1] == ("api",) and suffix != ".vue":
                return "web_server_route"
            return "web_page"
        if "app" in directories:
            if stem == "page":
                return "web_page"
            if stem == "route":
                return "web_server_route"
        if "server" in directories and {"api", "routes"}.intersection(directories):
            return "web_server_route"
        if ({"layouts", "layout"}.intersection(directories) or stem in {"app", "layout", "error"}
                or {"menu", "navigation", "header", "footer", "sidenav", "navbar", "sidebar", "topbar"}.intersection(stem_words)):
            return "web_shell"
        if ({"router", "routes", "middleware", "plugins"}.intersection(directories)
                or stem.startswith(("nuxt.config", "next.config", "vite.config", "router."))
                or stem_words.intersection({"route", "router", "middleware"})):
            return "web_registration"
    roles = set(candidate_roles(path))
    if "java_request" in roles:
        return "server_handler"
    if "java_event_or_job" in roles:
        return "background_entry"
    if roles.intersection({"entry_point", "java_bootstrap", "java_web_config"}):
        return "runtime_registration"
    return None


def feature_inventory(root, args, result):
    rows = []
    paths_listed = 0
    for path in source_files(root, args):
        paths_listed += 1
        kind = feature_entry_kind(path)
        if kind:
            rows.append({"path": path.as_posix(), "kind": kind})
    result["coverage"]["paths_listed"] = paths_listed
    result["entry_inventory"] = rows
    if args.review is None:
        return

    records = json.loads(args.review.read_text(encoding="utf-8-sig"))
    if not isinstance(records, dict):
        raise ValueError("Expected a review object keyed by source-relative inventory path.")
    expected = {row["path"] for row in rows}
    valid_status = {"documented", "redirect", "supporting", "unverified"}
    counts = dict.fromkeys(sorted(valid_status), 0)
    invalid = []
    unverified = []
    for path in sorted(expected.intersection(records)):
        entry = records[path]
        if (not isinstance(entry, dict) or not isinstance(entry.get("status"), str)
                or entry["status"] not in valid_status or not isinstance(entry.get("description"), str)
                or not entry["description"].strip()):
            invalid.append(path)
            continue
        counts[entry["status"]] += 1
        if entry["status"] == "unverified":
            unverified.append(path)
    missing = sorted(expected.difference(records))
    extra = sorted(records.keys() - expected)
    result["entry_review"] = {"missing": missing, "invalid": invalid, "extra": extra, "unverified": unverified,
                              "counts": counts, "complete": not (missing or invalid or extra)}


def read_text(root, relative, coverage):
    name = relative.as_posix()
    path = source_path(root, name)
    if not path.is_file():
        raise ValueError(f"Expected a regular source file: {name}")
    if path.stat().st_size > MAX_TEXT_BYTES:
        coverage["skipped"][name] = "file exceeds the byte limit"
        return None
    with path.open("rb") as file:
        data = file.read(MAX_TEXT_BYTES + 1)
    coverage["files_read"].append(name)
    coverage["bytes_read"] += len(data)
    if len(data) > MAX_TEXT_BYTES or b"\0" in data:
        coverage["skipped"][name] = "file exceeds the byte limit or contains NUL bytes"
        return None
    try:
        return data.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        coverage["skipped"][name] = "file is not UTF-8"
        return None


def evidence(relative, number, line):
    return {
        "path": relative.as_posix(),
        "line": number,
        "text": line[:MAX_LINE_CHARS],
        "line_truncated": len(line) > MAX_LINE_CHARS,
    }


def search(root, args, result):
    terms = [args.literal, *args.also]
    if any(not term.strip() for term in terms):
        raise ValueError("Search literals must be nonempty.")
    needles = [term.casefold() for term in terms]
    result["terms"] = terms
    result["ignore_comments"] = args.ignore_comments
    matches = result["matches"] = []
    coverage = result["coverage"]
    for index, relative in enumerate(source_files(root, args)):
        if index == args.max_files:
            coverage["stopped_at"] = "file limit"
            break
        lines = read_text(root, relative, coverage)
        if lines is None:
            continue
        try:
            searchable = uncomment_lines(relative, lines) if args.ignore_comments else lines
        except ValueError as error:
            coverage["skipped"][relative.as_posix()] = str(error)
            continue
        for number, line in enumerate(searchable, 1):
            folded = line.casefold()
            matched = [term for term, needle in zip(terms, needles) if needle in folded]
            if matched:
                if len(matches) == args.limit:
                    coverage["stopped_at"] = "match limit"
                    return
                matches.append({**evidence(relative, number, lines[number - 1]), "terms": matched})


def java_trace(root, args, result):
    coverage = result["coverage"]
    rows = result["hints"] = []
    inspected = 0
    for path in source_files(root, args):
        if path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if inspected >= args.max_files:
            coverage["stopped_at"] = "file limit"
            break
        inspected += 1
        lines = read_text(root, path, coverage)
        if lines is None:
            continue
        try:
            for number, kind, anchor in hints(path, lines):
                if len(rows) >= args.limit:
                    coverage["stopped_at"] = "hint limit"
                    return
                rows.append({**evidence(path, number, lines[number - 1]), "kind": kind, "anchor": anchor[:MAX_LINE_CHARS]})
        except ValueError as error:
            coverage["skipped"][path.as_posix()] = str(error)


def web_links(root, args, result):
    deployment = args.compose or args.gateway
    if deployment and not (args.trace_routes and args.environment):
        raise ValueError("Use --trace-routes and name the assumed --environment with deployment files.")
    if args.environment and not deployment:
        raise ValueError("--environment requires --compose or --gateway.")
    collect_links(root, args, result, source_files, read_text)
    if deployment:
        from deployment_routes import deployment_context
        deployment_context(root, args, result, read_text)


def unused_java(root, args, result):
    coverage = result["coverage"]
    candidates = result["candidates"] = []
    java_files = (path for path in source_files(root, args) if path.suffix.lower() == ".java")
    for index, path in enumerate(java_files):
        if index == args.max_files:
            coverage["stopped_at"] = "file limit"
            break
        lines = read_text(root, path, coverage)
        if lines is None:
            continue
        for candidate in private_method_hints(lines):
            if len(candidates) == args.limit:
                coverage["stopped_at"] = "candidate limit"
                return
            candidates.append({"path": path.as_posix(), **candidate})


def excerpt(root, args, result):
    end = args.end if args.end is not None else args.start + 79
    if not args.start <= end < args.start + 200:
        raise ValueError("Select an inclusive range of up to 200 lines.")
    relative = source_path(root, args.path).relative_to(root)
    lines = read_text(root, relative, result["coverage"])
    result["requested_lines"] = [args.start, end]
    result["lines"] = [
        evidence(relative, number, line)
        for number, line in enumerate((lines or [])[args.start - 1:end], args.start)
    ]


def anchor_status(lines, expected_line, literal, *, exact=False):
    def matches(line):
        return line == literal if exact else literal in line

    if expected_line <= len(lines) and matches(lines[expected_line - 1]):
        return {"status": "matched", "line": expected_line}

    locations = [number for number, line in enumerate(lines, 1) if matches(line)]
    if len(locations) == 1:
        return {"status": "moved", "line": locations[0]}
    if locations:
        return {
            "status": "ambiguous",
            "candidate_count": len(locations),
            "candidate_lines": locations[:10],
        }
    return {"status": "not_found"}


def verify(root, args, result):
    checks = []
    for name, raw_line, literal in args.at:
        try:
            expected_line = int(raw_line)
        except ValueError:
            raise ValueError(f"Expected an integer line number for {name}.") from None
        if expected_line < 1 or not literal.strip() or literal.splitlines() != [literal]:
            raise ValueError(f"Expected a positive line number and one nonempty literal for {name}.")
        checks.append((Path(name), expected_line, literal))

    result["scope"] = list(dict.fromkeys(path.as_posix() for path, _, _ in checks))
    anchors = result["anchors"] = []
    result["ignore_comments"] = args.ignore_comments
    coverage = result["coverage"]
    files = {}
    for path, expected_line, literal in checks:
        if path not in files:
            try:
                lines = read_text(root, path, coverage)
                if lines is not None and args.ignore_comments:
                    lines = uncomment_lines(path, lines)
                files[path] = (lines, "unreadable")
            except FileNotFoundError:
                coverage["skipped"][path.as_posix()] = "file not found"
                files[path] = (None, "missing_file")
            except (OSError, ValueError) as error:
                coverage["skipped"][path.as_posix()] = str(error)
                files[path] = (None, "unreadable")
        lines, failure = files[path]
        status = anchor_status(lines, expected_line, literal, exact=args.strict) if lines is not None else {"status": failure}
        anchors.append({
            "path": path.as_posix(), "expected_line": expected_line, "literal": literal, **status
        })


def add_source_scope_flags(command):
    command.add_argument("--name", action="append", default=[], help="Filename glob (repeatable)")
    command.add_argument("--exclude", action="append", default=[], help="Source-relative path to omit (repeatable)")


def add_scope_flags(command):
    add_source_scope_flags(command)
    command.add_argument("--limit", type=positive, default=20, help="Candidate samples per group or total matches")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    survey_cmd = commands.add_parser("survey", help="Group architecture candidates without reading file contents")
    survey_cmd.add_argument("paths", nargs="*", default=["."])
    add_scope_flags(survey_cmd)
    inventory_cmd = commands.add_parser("feature-inventory", help="List conventional entry files and check their review coverage")
    inventory_cmd.add_argument("paths", nargs="+")
    inventory_cmd.add_argument("--review", type=Path, help="JSON review keyed by source-relative entry path")
    add_source_scope_flags(inventory_cmd)
    search_cmd = commands.add_parser("search", help="Find literal anchors within explicit files or directories")
    search_cmd.add_argument("literal")
    search_cmd.add_argument("paths", nargs="+")
    search_cmd.add_argument("--also", action="append", default=[], help="Additional literal to find (repeatable)")
    search_cmd.add_argument("--ignore-comments", action="store_true")
    search_cmd.add_argument("--max-files", type=positive, default=200)
    add_scope_flags(search_cmd)
    trace_cmd = commands.add_parser("web-trace", aliases=["java-trace"],
                                    help="Collect view, request and storage candidates in selected sources")
    trace_cmd.add_argument("paths", nargs="+")
    trace_cmd.add_argument("--max-files", type=positive, default=200)
    add_scope_flags(trace_cmd)
    links_cmd = commands.add_parser("web-links", help="Pair HTTP and MyBatis evidence in explicit source scopes")
    links_cmd.add_argument("paths", nargs="+")
    links_cmd.add_argument("--max-files", type=positive, default=200)
    links_cmd.add_argument("--java-constants", action="store_true",
                           help="Pair Type.CONSTANT uses with static final declarations in the selected files")
    links_cmd.add_argument("--trace-routes", action="store_true",
                           help="Trace selected Nuxt requests through caller bindings and runtime config defaults")
    links_cmd.add_argument("--compose", help="Selected source-relative Compose declaration")
    links_cmd.add_argument("--gateway", help="Selected source-relative Nginx declaration")
    links_cmd.add_argument("--environment", help="Label for the explicitly selected deployment declarations")
    add_scope_flags(links_cmd)
    unused_cmd = commands.add_parser("unused-java", help="Find private Java methods needing usage checks")
    unused_cmd.add_argument("paths", nargs="+")
    unused_cmd.add_argument("--max-files", type=positive, default=200)
    add_scope_flags(unused_cmd)
    read_cmd = commands.add_parser("read", help="Return a numbered excerpt from one file")
    read_cmd.add_argument("path")
    read_cmd.add_argument("--start", type=positive, default=1)
    read_cmd.add_argument("--end", type=positive)
    verify_cmd = commands.add_parser("verify", help="Check file and line anchors against current source")
    verify_cmd.add_argument("--ignore-comments", action="store_true")
    verify_cmd.add_argument("--strict", action="store_true",
                            help="Require complete matching lines at all cited positions and exit nonzero on mismatch")
    verify_cmd.add_argument("--at", nargs=3, action="append", required=True, metavar=("PATH", "LINE", "LITERAL"))
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error("--root must be an existing directory")

    result = {
        "action": args.action,
        "scope": [],
        "coverage": {"files_read": [], "bytes_read": 0, "skipped": {}},
    }
    if hasattr(args, "paths"):
        result.update(scope=args.paths, name_filters=args.name, excluded_paths=args.exclude)
    elif args.action == "read":
        result["scope"] = [args.path]
    try:
        handlers = {
            "survey": survey, "feature-inventory": feature_inventory, "search": search, "read": excerpt, "verify": verify,
            "web-trace": java_trace, "java-trace": java_trace, "web-links": web_links, "unused-java": unused_java,
        }
        handlers[args.action](args.root.resolve(), args, result)
    except (OSError, ValueError) as error:
        result["error"] = str(error)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if "error" in result or ("entry_review" in result and not result["entry_review"]["complete"]):
        return 1
    return int(args.action == "verify" and args.strict and any(a["status"] != "matched" for a in result["anchors"]))


if __name__ == "__main__":
    raise SystemExit(main())
