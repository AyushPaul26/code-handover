# Security

Code Handover reads a local source tree and writes Markdown into a handover folder you choose. It makes no network requests and starts no other programs.

## What the tools do

| Part | Reads | Writes |
|---|---|---|
| `scripts/*.py` (Python 3.9+, standard library only) | The source root you pass with `--root` (text files only, size-capped; dependency caches and secret-style env files are skipped) | The `--output` handover folder: Markdown notes and `.code-handover/` evidence records. Nothing else |
| `hooks/session-start.cjs` (optional, plugin installs only) | `docs/` in the session folder, to find an existing `index.md` | Nothing. It prints one line of context |
| `SKILL.md` and `references/` | – | – |

## Guarantees checked by tests

`tests/test_security.py` fails the build if a Python tool imports a network or process module (`socket`, `subprocess`, `http`, `urllib.request`, `requests`, `ctypes`, `pickle` and similar) or calls `eval`, `exec`, `os.system`. It also fails if the hook uses anything but `node:fs` and `node:path`, or if a skill document tells the agent to download or pipe a script into a shell.

## What gets stored

Evidence records (`.code-handover/*.json` next to each note) hold file paths relative to the source root, line numbers and SHA-256 fingerprints of reviewed lines. They do not contain source text or absolute paths, so the handover folder can be committed.

The generated Markdown does quote what the author chose to cite. Review notes the way you would review any document before publishing them.

## Running in CI on pull requests

Evidence records are committed, so a pull request can change them. `check` treats them as untrusted: it reads only files below the `--root` you give (secret-style files and links are refused), compares fingerprints, and prints paths and statuses, never file content. Text that originates in a pull request (claim names, paths, route entries) is escaped before it is written as a GitHub workflow command, so it cannot start another command. `tests/test_handover.py` covers this. The action needs `contents: read` only.

## Reporting a problem

Open an issue on the repository. For anything sensitive, use GitHub's private vulnerability reporting on the repository's Security tab.
