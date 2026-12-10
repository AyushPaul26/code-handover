"""Packaging contract: manifests agree, referenced files exist and documentation links resolve."""

from pathlib import Path
from urllib.parse import unquote
import json
import re
import subprocess
import sys
import unittest

from support import HOOK, PLUGIN, PROBE, REPO, SCRIPTS, WRITER

CLAUDE_MANIFEST = PLUGIN / ".claude-plugin/plugin.json"
CODEX_MANIFEST = PLUGIN / ".codex-plugin/plugin.json"
SKILLS = PLUGIN / "skills"
MARKDOWN_LINK = re.compile(r"(?<!\\)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_REFERENCE = re.compile(r'(?:src|href)="([^"]+)"')


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def frontmatter(path):
    text = Path(path).read_text(encoding="utf-8")
    block = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
    assert block, f"{path} has no frontmatter"
    return dict(line.split(": ", 1) for line in block.group(1).splitlines() if ": " in line)


class ManifestTests(unittest.TestCase):
    def test_clients_install_the_same_package(self):
        claude, codex = load(CLAUDE_MANIFEST), load(CODEX_MANIFEST)
        for field in ("name", "version", "description", "license", "repository", "homepage"):
            with self.subTest(field=field):
                self.assertTrue(claude.get(field))
                self.assertEqual(claude[field], codex[field])
        self.assertRegex(claude["version"], r"^\d+\.\d+\.\d+$")
        self.assertIn(claude["license"], (REPO / "LICENSE").read_text(encoding="utf-8").splitlines()[0])

    def test_readme_names_the_released_package_version(self):
        version = load(CLAUDE_MANIFEST)["version"]
        self.assertIn(f"**{version}**", (REPO / "README.md").read_text(encoding="utf-8"))

    def test_changelog_has_an_entry_for_the_current_version(self):
        version = load(CLAUDE_MANIFEST)["version"]
        self.assertRegex((REPO / "CHANGELOG.md").read_text(encoding="utf-8"), rf"(?m)^## {re.escape(version)}\b")

    def test_core_skill_stays_short_and_keeps_its_stop_points(self):
        text = (SKILLS / "code-handover/SKILL.md").read_text(encoding="utf-8")
        self.assertLess(len(text.encode("utf-8")), 6000)
        self.assertIn("인수인계", frontmatter(SKILLS / "code-handover/SKILL.md")["description"])
        self.assertIn("Ask once and end the turn", text)
        self.assertIn("handover.py validate", text.replace("`handover.py validate`", "handover.py validate"))

    def test_action_runs_the_packaged_checker(self):
        action = (REPO / "action.yml").read_text(encoding="utf-8")
        tool = re.search(r"github\.action_path \}\}/(\S+handover\.py)", action)
        self.assertTrue(tool and (REPO / tool[1]).is_file())
        self.assertIn("--strict", action)

    def test_marketplaces_point_at_the_plugin_directory(self):
        name = load(CLAUDE_MANIFEST)["name"]
        claude = load(REPO / ".claude-plugin/marketplace.json")
        codex = load(REPO / ".agents/plugins/marketplace.json")
        for entry, source in ((claude["plugins"][0], claude["plugins"][0]["source"]),
                              (codex["plugins"][0], codex["plugins"][0]["source"]["path"])):
            self.assertEqual(entry["name"], name)
            self.assertEqual((REPO / source).resolve(), PLUGIN.resolve())

    def test_codex_manifest_paths_exist(self):
        codex = load(CODEX_MANIFEST)
        for field in ("skills", "hooks"):
            self.assertTrue((PLUGIN / codex[field]).exists(), field)

    def test_hook_configuration_runs_the_shipped_script(self):
        hooks = load(PLUGIN / "hooks/hooks.json")["hooks"]["SessionStart"]
        commands = [hook["command"] for group in hooks for hook in group["hooks"]]
        self.assertTrue(all("session-start.cjs" in command for command in commands))
        self.assertTrue(HOOK.is_file())


class SkillTests(unittest.TestCase):
    def test_each_skill_directory_declares_its_own_name(self):
        directories = sorted(path for path in SKILLS.iterdir() if path.is_dir())
        self.assertEqual([d.name for d in directories], ["code-handover", "handover-audit", "handover-review"])
        for directory in directories:
            with self.subTest(skill=directory.name):
                meta = frontmatter(directory / "SKILL.md")
                self.assertEqual(meta["name"], directory.name)
                self.assertTrue(meta["description"].strip())

    def test_development_entry_point_uses_the_canonical_skill(self):
        local = REPO / ".agents/skills/code-handover-local/SKILL.md"
        self.assertTrue(frontmatter(local)["name"].startswith("code-handover"))
        target = (local.parent / "../../../plugins/code-handover/skills/code-handover/SKILL.md").resolve()
        self.assertTrue(target.is_file())
        self.assertIn("plugins/code-handover/skills/code-handover/SKILL.md", local.read_text(encoding="utf-8"))


class DocumentationLinkTests(unittest.TestCase):
    def documents(self):
        roots = [REPO / "README.md", REPO / "CONTRIBUTING.md", REPO / "docs/INSTALLATION.md",
                 REPO / "benchmarks", REPO / "examples", SKILLS]
        for root in roots:
            yield from ([root] if root.is_file() else sorted(root.rglob("*.md")))

    def test_relative_links_and_images_resolve(self):
        broken = []
        for document in self.documents():
            text = document.read_text(encoding="utf-8")
            for target in (*MARKDOWN_LINK.findall(text), *HTML_REFERENCE.findall(text)):
                if re.match(r"^(?:[a-z][a-z0-9+.-]*:|#|<)", target, re.I):
                    continue
                path = unquote(target.split("#", 1)[0])
                if path and not (document.parent / path).exists():
                    broken.append(f"{document.relative_to(REPO).as_posix()} -> {target}")
        self.assertEqual(broken, [])


class TemplateDocumentationTests(unittest.TestCase):
    def test_workflow_lists_the_section_keys_of_every_template(self):
        skill = PLUGIN / "skills/code-handover/references"
        workflow = (skill / "workflow.md").read_text(encoding="utf-8")
        templates = sorted((skill / "templates").glob("*.md"))
        self.assertTrue(templates)
        for template in templates:
            keys = list(dict.fromkeys(re.findall(r"\$(\w+)", template.read_text(encoding="utf-8"))))
            row = f"| `{template.stem}` | " + ", ".join(f"`{key}`" for key in keys) + " |"
            self.assertIn(row, workflow, f"workflow.md must list the sections of the {template.stem} template")


class SourceHygieneTests(unittest.TestCase):
    def test_python_sources_hold_no_control_characters(self):
        # A "\b" written through a shell once became a backspace and silently changed a pattern.
        bad = [str(path.relative_to(REPO)) for folder in (PLUGIN, REPO / "tests", REPO / "benchmarks")
               for path in folder.rglob("*.py")
               if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", path.read_text(encoding="utf-8"))]
        self.assertEqual(bad, [])


class DocumentedCommandTests(unittest.TestCase):
    """Commands written in the skill guides must exist in the shipped CLIs."""

    CALL = re.compile(r"\b(probe|handover)\.py[\"']?\s+([^`\n]+)")

    @staticmethod
    def help_text(script, *args):
        done = subprocess.run([sys.executable, "-B", str(script), *args, "-h"], capture_output=True, check=True)
        return done.stdout.decode("utf-8")

    def test_documented_subcommands_and_flags_exist(self):
        helps, checked = {}, 0
        for guide in sorted(SKILLS.rglob("*.md")):
            for script_name, call in self.CALL.findall(guide.read_text(encoding="utf-8")):
                script = PROBE if script_name == "probe" else WRITER
                main = helps.setdefault((script, None), self.help_text(script))
                choices = set(re.search(r"\{([^}]+)\}", main).group(1).split(","))
                tokens = [token.strip("[]") for token in call.split()]
                command = next((token for token in tokens if token in choices), None)
                self.assertIsNotNone(command, f"{guide.name}: no subcommand in `{script_name}.py {call}`")
                sub = helps.setdefault((script, command), self.help_text(script, command))
                for flag in (token for token in tokens if token.startswith("--")):
                    exact = re.compile(r"(?<![\w-])" + re.escape(flag) + r"(?![\w-])")
                    self.assertTrue(exact.search(main) or exact.search(sub),
                                    f"{guide.name}: {script_name}.py {command} lacks {flag}")
                checked += 1
        self.assertGreater(checked, 10)

    def test_every_script_the_guides_name_is_shipped(self):
        names = set(re.findall(r"scripts/([\w]+\.py)", "".join(
            guide.read_text(encoding="utf-8") for guide in SKILLS.rglob("*.md"))))
        self.assertTrue(names)
        for name in names:
            self.assertTrue((SCRIPTS / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
