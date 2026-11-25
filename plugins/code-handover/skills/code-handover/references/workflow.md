# Markdown layout and update rules

Resolve a relative destination against the source root unless the user specified another base.

## Handover documents

- `index.md` is the entry point. Record the source root, date, Git basis, mode (`domains` or `flow`), scope, domain depth when applicable, output language and destination. Summarize service responsibilities, execution units and entry points observed within scope. Give each candidate domain representative evidence and a confidence qualifier where the boundary is uncertain. Identify partial coverage and link the detail notes. Depth 1 or an architecture overview needs only the index.
- For depth 2 or 3, use a stable lowercase kebab-case filename per domain and a heading per feature. At depth 2, give its purpose, entry point and representative evidence. At depth 3, explain the trigger, branches, identifiers and state changes. For a cross-domain flow, use one `flows/<workflow>.md` and keep calls and events in execution order.
- For a workflow, show the essential steps in execution order. Give each cross-component handoff a caller or publisher, receiver or destination, data passed, and source evidence. Label a missing receiver as unverified at that step. Use a short table, or a Mermaid diagram when branching or several handoffs benefit from it.
- Lead a detail note with the business answer and the first file and symbol to open. Follow with the entry point, behavior and data changes, supporting code and open questions. Include the analysis date and source basis. Place evidence next to its claim. Display paths relative to the source root; resolve clickable targets from the containing Markdown file, including when the output is outside the repository. If a portable relative link is unavailable, use the source-relative path as code alongside the symbol.
- In a feature entry, cite a registration or binding for the entry point and a call, branch, query or mapping for any claim about its behavior. Use the [evidence rules](evidence.md) to handle conflicting notes and code. Keep unresolved behavior distinct from confirmed registrations.
- Summarize coverage for this run, distinguishing candidate filenames, content searches and opened files. On a partial rerun, keep existing valid links to unselected notes and distinguish those earlier notes from the current analysis.

## Before the first write

With Python available, use the packaged writer for all file output. Keep the plan in memory or a temporary UTF-8 JSON file outside the destination. First run `python handover.py --output <destination> inspect index.md <selected-notes...>` from the skill's scripts directory. For each existing target copy its raw-file `revision` into the plan as `previous` when you read the version you intend to update. Re-read and merge when the saved revision has changed.

Example plan for a source file whose first line is exactly `register("/items");`:

```json
{
  "documents": {
    "index.md": {"body": "# Handover\n\n[Items](items.md)\n"},
    "items.md": {
      "body": "# Items\n\nThe app registers /items in routes.js, line 1.\n",
      "claims": {
        "Item route registration": [
          {"path": "routes.js", "line": 1, "text": "register(\"/items\");"}
        ]
      }
    }
  }
}
```

For each material behavior, give a stable claim name and the exact complete lines you reviewed, without an extra newline after the last line. Include separate spans for related routing, branches, calls, queries or configuration. Make the block wide enough to capture changes that can alter the claim. The saved note contains their fingerprints and source locations. A navigation-only index may omit claims.

Track a policy at its use site and in the files that define it. Before saving, ask which claim would become stale if only a threshold, allowed set, error mapping or query boundary changed. Attach that declaration to every affected claim (including a policy repeated in the index), or keep the policy in one detail note and link to it from the index.

1. Work out the complete set of paths in memory, including `index.md` and every selected detail note. Consult the existing index for the same domain or flow so a rerun reuses its path. A path already assigned to another scope needs a distinct filename. Preserve unselected notes.
2. Inspect every intended target. A new path can be created. An existing file can be refreshed automatically only when its first line contains the generated marker below and the computed body hash matches. Missing or invalid markers, hash mismatches and unverifiable contents require a user choice.
3. If any target needs that choice, list the affected paths in chat and ask for another destination or permission to replace the named files. **End the turn before creating directories, detail files or an index.** After the reply, resolve the complete set again. A confirmed destination alone authorizes no replacement of manually written or edited files.

## Save and resume

Use the first line `<!-- code-handover generated sha256:<digest> -->` on generated files when hashing is available. Compute the lowercase SHA-256 hex digest of the UTF-8 body after the marker line, normalizing CRLF to LF and preserving the final newline exactly as written. This also allows verification of existing generated notes. If hashing is unavailable, identify newly written files as requiring confirmation on future updates.

Run `python handover.py --output <destination> save --root <source> --plan <plan.json>` (or pass the JSON through UTF-8 stdin). Supply document bodies without generated headers. Link each selected note from the merged index and retain links to earlier notes. Use source-relative paths for evidence spans and Markdown-relative paths for clickable links. File checks cover local inline links and reference definitions used by the notes. Use angle brackets or percent encoding for paths containing spaces. URL fragments and remote destinations require separate checks.

The writer validates the full plan before publishing, skips identical documents and publishes the index last. A conflict reports the affected names and current revisions. Only after explicit approval to replace a specific manual file, pass its revision and `--replace <name>`. On interruption use `written` and `pending`, then inspect the current revisions and retry. Each file is published individually. If Python is unavailable, follow the same inspection, collision and index-last rules manually and record that fingerprint checks were unavailable.

## Refresh changed evidence

Run `python handover.py --output <destination> check --root <source> [notes...]`. An explicit note list checks just those notes. The default reads the index and the notes it links. Read `note_issues` as well as `review`. Older notes without fingerprints are `untracked`; establish their first baseline by reading the supporting code. An edited index needs inspection before using it to discover notes.

Reopen the changed span, or relocate a moved or ambiguous span, then follow the affected call, condition or query far enough to verify its meaning. Update the statement and its reviewed excerpts in the same save. When submitting a tracked note, supply the full set of its claims. You may reuse its identical visible body without resubmitting claims to preserve the previous baseline. The check reads each referenced source file once per run. It detects changes to recorded spans; new callers, new features and configuration outside those spans require discovery.
