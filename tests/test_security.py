"""The plugin only reads local files and writes the handover folder. Keep it that way."""

import ast
import re
import unittest

from support import HOOK, PLUGIN, SCRIPTS

BANNED_MODULES = {
    "socket", "ssl", "subprocess", "requests", "http", "urllib.request", "urllib3", "httpx", "aiohttp",
    "ftplib", "smtplib", "telnetlib", "xmlrpc", "ctypes", "pickle", "marshal", "multiprocessing", "webbrowser",
}
BANNED_NAME_CALLS = {"eval", "exec", "compile", "__import__"}
BANNED_ATTRIBUTE_CALLS = {"system", "popen", "startfile"}
BANNED_NODE = re.compile(r"child_process|node:(?:http|https|net|dgram|tls|dns|worker_threads|vm)\b|\bfetch\s*\(|\beval\s*\(|new Function")


def banned_import(name):
    return any(name == banned or name.startswith(banned + ".") for banned in BANNED_MODULES)


class NoNetworkOrExecutionTests(unittest.TestCase):
    def test_python_tools_import_no_network_or_process_modules_and_call_no_dynamic_code(self):
        files = sorted(SCRIPTS.glob("*.py"))
        self.assertTrue(files)
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""] + [f"{node.module}.{alias.name}" for alias in node.names]
                else:
                    names = []
                for name in names:
                    self.assertFalse(banned_import(name), f"{path.name}:{node.lineno} imports {name}")
                if isinstance(node, ast.Call):
                    function = node.func
                    if isinstance(function, ast.Name):
                        self.assertNotIn(function.id, BANNED_NAME_CALLS, f"{path.name}:{node.lineno} calls {function.id}")
                    elif isinstance(function, ast.Attribute):
                        self.assertNotIn(function.attr, BANNED_ATTRIBUTE_CALLS,
                                         f"{path.name}:{node.lineno} calls {function.attr}")

    def test_session_hook_uses_only_file_system_and_path_modules(self):
        source = HOOK.read_text(encoding="utf-8")
        self.assertEqual(sorted(set(re.findall(r'require\("([^"]+)"\)', source))), ["node:fs", "node:path"])
        self.assertIsNone(BANNED_NODE.search(source))

    def test_skill_files_have_no_pipe_to_shell_or_download_instructions(self):
        risky = re.compile(r"curl\s|wget\s|Invoke-WebRequest|\|\s*(?:sh|bash)\b|chmod\s+\+x")
        for path in PLUGIN.rglob("*.md"):
            self.assertIsNone(risky.search(path.read_text(encoding="utf-8")), str(path))


if __name__ == "__main__":
    unittest.main()
