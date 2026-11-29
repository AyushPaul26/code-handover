"""Trace selected Nuxt calls through source bindings. All destinations are candidates."""

import posixpath
import re
from pathlib import Path
from urllib.parse import urlsplit

from nuxt_requests import NUXT_CONFIG, fields, literal, options_at, simple_path, with_base
from source_lex import MARKUP_COMMENT, SCRIPT_BLOCK, blank, client_views


NAME = r'[A-Za-z_$][\w$]*'
BRANCH = re.compile(r'\bconst\s+(' + NAME + r')\s*=\s*import\.meta\.(server|client)\s*\?\s*'
                    r'(' + NAME + r')\.((?:public\.)?\w+)\s*:\s*\3\.((?:public\.)?\w+)[ \t]*;?[ \t]*(?:\n|$)')
SERVICE_IMPORT = re.compile(r"""\bimport\s*\{\s*(\w+)\s*\}\s*from\s*['"]([.~@][\w./@~-]*)['"]""")
INJECTION = re.compile(r'\bconst\s*\{\s*(\$\w+)\s*\}\s*=\s*useNuxtApp\(\s*\)')
VERBS = r'get|post|put|delete|patch'
CONFIG_EXPORT = re.compile(r'\bexport\s+default\s+defineNuxtConfig\(\s*\{')
PLUGIN_EXPORT = re.compile(r'\bexport\s+default\s+defineNuxtPlugin\s*\(')
PLUGIN_CALLBACK = re.compile(r'\s*(?:async\s+)?(?:\([^()]*\)|\w+)\s*=>\s*\{')
PROVIDE = re.compile(r'\b(?:return\s*\{\s*provide\s*:\s*\{|provide\s*:\s*\{)')
URL_BASE = re.compile(r'(?:https?://[\w.-]+(?::\d+)?(?:/[\w./~-]*)?|/[\w./~-]*)')
BINDING_END = r'(?![\w$])'


class Script:
    def __init__(self, path, lines):
        self.path = path
        body = "\n".join(lines)
        markup = path.suffix.lower() == ".vue"
        self.source, self.code = client_views(body, markup=markup)
        self.blocks = [(0, len(body))]
        if markup:
            visible = MARKUP_COMMENT.sub(lambda m: blank(m.group()), body)
            self.blocks = [match.span(1) for match in SCRIPT_BLOCK.finditer(visible)]

    def at(self, offset):
        return {"path": self.path.as_posix(), "line": self.code.count("\n", 0, offset) + 1}

    def matches(self, pattern):
        return (m for m in pattern.finditer(self.source) if not self.code[m.start()].isspace())

    def enclosing_brace(self, start, position):
        stack = []
        for brace in re.finditer(r'[{}]', self.code[start:position]):
            if brace.group() == "{":
                stack.append(start + brace.start())
            elif stack:
                stack.pop()
        return stack[-1] if stack else None

    def visible_at(self, declaration, use):
        for start, end in self.blocks:
            if not start <= declaration < use < end:
                continue
            brace = self.enclosing_brace(start, declaration)
            if brace is None:
                return True
            _, closing = fields(self.code, brace)
            return closing is not None and use < closing
        return False

    def reassigned_before(self, name, start, end):
        assignment = (r'(?<![\w$.])' + re.escape(name) + BINDING_END +
                      r'\s*(?:=(?!=|>)|[+\-*/%]=|\+\+|--)')
        return re.search(assignment, self.code[start:end]) is not None


def members(script, opening):
    """Only index plain object keys. Spreads or duplicate keys invalidate the object."""
    spans, end = fields(script.code, opening)
    if end is None:
        return {}
    found = {}
    for a, b in spans:
        if not script.source[a:b].strip():
            continue
        match = re.match(r'\s*(\w+)\s*:\s*', script.source[a:b])
        if not match or match[1] in found:
            return {}
        start = a + match.end()
        found[match[1]] = (start, script.source[start:b].strip())
    return found


def config_key(script, key):
    declaration = CONFIG_EXPORT.search(script.code)
    if not declaration:
        return {}
    item = members(script, declaration.end() - 1).get("runtimeConfig")
    if not item or script.code[item[0]] != "{":
        return {}
    opening, _ = item
    parts = key.split(".")
    for index, name in enumerate(parts):
        item = members(script, opening).get(name)
        if not item:
            return {}
        opening, expression = item
        if index < len(parts) - 1 and script.code[opening] != "{":
            return {}
    result = {"declaration": script.at(opening),
              "runtime_env": "NUXT_" + re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', key.replace(".", "_")).upper()}
    result["expression_env_names"] = sorted(set(re.findall(r'\bprocess\.env\.(\w+)', script.code[opening:opening + len(expression)])))
    # Keep origins and paths from simple defaults. Queries and credentials need source inspection.
    match = re.fullmatch(r'process\.env\.(\w+)\s*(?:\|\||\?\?)\s*(.+)', expression, re.S)
    if match:
        result["default_env"] = match[1]
        expression = match[2]
    value = literal(expression)
    if value and not value.startswith("//") and URL_BASE.fullmatch(value):
        parsed = urlsplit(value)
        path = parsed.path or "/"
        if not simple_path(path):
            return result
        result["default_path"] = path
        if parsed.netloc:
            result["default_origin"] = f"{parsed.scheme}://{parsed.netloc}"
    return result


def branch_at(script, number):
    for m in BRANCH.finditer(script.code):
        if script.at(m.start())["line"] != number:
            continue
        binding = re.escape(m[3])
        declared = list(re.finditer(r'\bconst\s+' + binding + r'\s*=\s*useRuntimeConfig\(\s*\)', script.code))
        if (len(declared) == 1 and script.visible_at(declared[0].start(), m.start())
                and not script.reassigned_before(m[3], declared[0].end(), m.start())):
            sides = ("ssr", "browser") if m[2] == "server" else ("browser", "ssr")
            return list(zip(sides, (m[4], m[5]))), script.at(m.start())
    return [], None


def provides(plugin, injection):
    if not PLUGIN_EXPORT.search(plugin.code):
        return False
    name = re.escape(injection[1:])
    call = re.compile(r'''\b\w+\.provide\(\s*['"]''' + name + r'''['"]\s*,''')
    if any(plugin.matches(call)):
        return True
    for declaration in PROVIDE.finditer(plugin.code):
        if re.match(r'\s*' + name + r'\s*[:},]', plugin.code[declaration.end():]):
            return True
        if name in members(plugin, declaration.end() - 1):
            return True
    return False


def wrapper(plugin, injection, verb):
    """Recognize a provided object method forwarding method + URL to a local $fetch."""
    name = re.escape(injection[1:])
    code = plugin.code
    exported = PLUGIN_EXPORT.search(code)
    callback = PLUGIN_CALLBACK.match(code, exported.end()) if exported else None
    if not callback:
        return
    start = callback.end() - 1
    _, end = fields(code, start)
    if end is None:
        return
    pattern = re.compile(r'\breturn\s*\{\s*provide\s*:\s*\{\s*' + name + r'\s*\}\s*\}')
    provided = [match for match in pattern.finditer(code, start, end)
                if plugin.enclosing_brace(start, match.start()) == start]
    declarations = re.compile(r'\bconst\s+' + name + r'\s*=\s*\{')
    obj = list(declarations.finditer(code, start, end))
    if len(provided) != 1 or len(obj) != 1 or not plugin.visible_at(obj[0].start(), provided[0].start()):
        return
    member = members(plugin, obj[0].end() - 1).get(verb)
    if not member:
        return
    start, expr = member
    forwarded = re.fullmatch(r"""\(\s*(\w+)\s*(?::\s*string)?\s*(?:,[^()]*)?\)\s*=>\s*
        (\w+)\(\s*['"](GET|POST|PUT|DELETE|PATCH)['"]\s*,\s*\1\s*(?:,[^()]*)?\)""", expr, re.X)
    if not forwarded:
        return
    function = list(re.finditer(r'\bfunction\s+' + re.escape(forwarded[2]) +
                                r'\s*\(\s*(\w+)(?:\s*:\s*\w+)?\s*,\s*(\w+)\b', code))
    if len(function) != 1:
        return
    fn = function[0]
    # Typed return objects may precede the body. Identify the closing brace of the function body.
    signature = re.match(r'[^)]*\)\s*(?::\s*Promise<[^>]*>)?\s*\{', plugin.source[fn.end():])
    if not signature:
        return
    body = fn.end() + signature.end() - 1
    _, end = fields(code, body)
    if end is None:
        return
    sinks = list(re.finditer(r'(?<![\w$.])\$fetch\s*\(\s*' + re.escape(fn[2]) + r'\s*,\s*\{', code[body:end]))
    if len(sinks) != 1:
        return
    sink = body + sinks[0].start()
    opening = body + sinks[0].end() - 1
    _, close = fields(code, opening)
    if close is None:
        return
    # A comma in a TypeScript cast is not an ofetch option separator.
    options_code = re.sub(r'\bas\s+Record<\s*\w+\s*,\s*\w+\s*>', lambda m: blank(m.group()), code[opening:close])
    opts = options_at(plugin.source[opening:close], options_code, 0, close-opening)
    if not opts or opts.get("method", (None,))[0] != fn[1] or "baseURL" not in opts:
        return
    branches = [m for m in BRANCH.finditer(code, 0, body) if m[1] == opts["baseURL"][0]]
    if (len(branches) == 1 and plugin.visible_at(branches[0].start(), sink)
            and not plugin.reassigned_before(branches[0][1], branches[0].end(), sink)
            and not any(plugin.reassigned_before(fn[index], body + 1, sink) for index in (1, 2))):
        return forwarded[3], plugin.at(branches[0].start())["line"], [
            dict(plugin.at(provided[0].start()), kind="provider"),
            dict(plugin.at(start), kind="forward"),
            dict(plugin.at(sink), kind="transport"),
        ]


def service_calls(caller, app, scripts):
    injected = list(INJECTION.finditer(caller.code))
    if len(injected) != 1:
        return
    token = injected[0][1]
    direct = re.compile(r'(?<![\w$.])' + re.escape(token) + r"""\.(""" + VERBS + r""")\s*\(\s*(['"])([^'"\s]+)\2\s*(?=[,)])""")
    for hit in caller.matches(direct):
        if caller.visible_at(injected[0].start(), hit.start()) and simple_path(hit[3]):
            yield caller.at(hit.start()), token, hit[1], hit[3], [dict(caller.at(injected[0].start()), kind="inject")]
    for imp in caller.matches(SERVICE_IMPORT):
        symbol, spec = imp.groups()
        base = app / spec[2:] if spec.startswith(("~/", "@/")) else caller.path.parent / spec
        base = Path(posixpath.normpath(base.as_posix()))
        found = [s for p, s in scripts.items() if p == base or
                 (not base.suffix and p.with_suffix("") == base and p.suffix in {".js", ".ts", ".mjs"})]
        if len(found) != 1:
            continue
        service = found[0]
        exported = list(re.finditer(r'\bexport\s+const\s+' + symbol + r'\s*=\s*\{', service.code))
        if len(exported) != 1:
            continue
        spans, export_end = fields(service.code, exported[0].end() - 1)
        if export_end is None:
            continue
        members_by_name = {}
        for start, end in spans:
            if not service.source[start:end].strip():
                continue
            member = re.match(r'\s*(?:async\s+)?(\w+)\s*([:(])', service.source[start:end])
            if not member or member[1] in members_by_name:
                break
            members_by_name[member[1]] = (start, end)
        else:
            yield from forwarded_calls(caller, imp, injected[0], symbol, service, members_by_name)


def forwarded_calls(caller, imp, injected, symbol, service, members_by_name):
    token = injected[1]
    calls = re.compile(r'(?<![\w$.])' + symbol + r'\.(\w+)\s*\(\s*' + re.escape(token) + r'\s*(?=[,)])')
    for call in calls.finditer(caller.code, injected.end()):
        if call[1] not in members_by_name or not caller.visible_at(injected.start(), call.start()):
            continue
        start, end = members_by_name[call[1]]
        method = re.compile(r'\s*(?:async\s+)?' + call[1] + r'\s*\(\s*(\w+)\s*(?:,[^()]*)?\)\s*\{')
        declaration = method.match(service.code, start, end)
        if not declaration:
            continue
        receiver = declaration[1]
        request = re.compile(r'(?<![\w$.])' + receiver + r"""\.(""" + VERBS + r""")\s*\(\s*(['"])([^'"\s]+)\2\s*(?=[,)])""")
        for hit in request.finditer(service.source, declaration.end(), end):
            if (simple_path(hit[3]) and not service.code[hit.start()].isspace()
                    and not service.reassigned_before(receiver, declaration.end(), hit.start())):
                yield caller.at(call.start()), token, hit[1], hit[3], [
                    dict(caller.at(imp.start()), kind="import"),
                    dict(caller.at(injected.start()), kind="inject"),
                    dict(service.at(hit.start()), kind="service_request"),
                ]


def trace_routes(scripts, configs, requests, groups, limit):
    traces = []

    def emit(request, app, side, key, steps, path=None, reason=None):
        if len(traces) >= limit:
            return
        method = request.get("method")
        candidates = groups.get(("http", f"{method} {path}"), {}).get("handler", []) if path else []
        status = "unresolved"
        if len(candidates) > 1:
            status = "ambiguous"
        elif candidates:
            status = "conditional"
        boundary = reason or ("service_binding" if candidates else "handler_mapping")
        traces.append(dict(request=request, app=app.as_posix() if app is not None else None, side=side,
                           config_key=key, steps=steps, candidate_path=path, handlers=candidates,
                           status=status, boundary=boundary))

    def expand(request, app, config, src, line, steps):
        sides, branch = branch_at(src, line)
        if not sides:
            emit(request, app, "unknown", None, steps, reason="runtime_branch")
        for side, key in sides:
            if (src.path.name.endswith((".server.ts", ".server.js")) and side == "browser"
                    or src.path.name.endswith((".client.ts", ".client.js")) and side == "ssr"):
                continue
            setting = config_key(config, key)
            base = setting.get("default_path")
            path = None
            if "default_origin" in setting:
                # ufo checks the prefix against the full base URL before joining.
                relative = request["request_path"].lstrip("/")
                path = base.rstrip("/") + ("/" + relative if relative else "") or "/"
            elif base:
                path = with_base(request, base).get("resolved_path")
            reason = None if path else ("runtime_default_expression" if setting else "config_declaration")
            emit(request, app, side, key, steps + [dict(branch, kind="runtime_base", **setting)], path, reason)

    provider_cache = {}
    for caller in scripts.values():
        if NUXT_CONFIG.fullmatch(caller.path.name):
            continue
        roots = [p for p in configs if p in caller.path.parents]
        app = max(roots, key=lambda p: len(p.parts), default=None)
        config = configs[app][0] if app is not None and len(configs[app]) == 1 else None
        for req in requests.get(caller.path, []):
            if len(traces) >= limit:
                return traces
            if config and req.get("base_declaration_line") and req.get("reason") == "unresolved_base_url":
                request = {name: req[name] for name in ("path", "line", "method", "request_path")}
                expand(request, app, config, caller, req["base_declaration_line"], [])
            else:
                emit(req, app, "unknown", None, [], req.get("resolved_path"), req.get("reason"))
        if not config:
            continue
        plugins = [s for p, s in scripts.items() if p.parent == app / "plugins"]
        for call, injection, verb, url, steps in service_calls(caller, app, scripts):
            if len(traces) >= limit:
                return traces
            cache_key = (app, injection)
            if cache_key not in provider_cache:
                provider_cache[cache_key] = [p for p in plugins if provides(p, injection)]
            providers = provider_cache[cache_key]
            request = dict(call, request_path=url)
            info = wrapper(providers[0], injection, verb) if len(providers) == 1 else None
            if not info:
                emit(request, app, "unknown", None, steps, reason="injected_client_provider")
                continue
            plugin = providers[0]
            method, line, forwarding = info
            request["method"] = method
            expand(request, app, config, plugin, line, steps + forwarding)
    return traces
