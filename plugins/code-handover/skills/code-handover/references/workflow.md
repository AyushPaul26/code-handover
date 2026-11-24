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

1. Work out the complete set of paths in memory, including `index.md` and every selected detail note. Consult the existing index for the same domain or flow so a rerun reuses its path. A path already assigned to another scope needs a distinct filename. Preserve unselected notes.
2. Inspect every intended target. A new path can be created. An existing file can be refreshed automatically only when its first line contains the generated marker below and the computed body hash matches. Missing or invalid markers, hash mismatches and unverifiable contents require a user choice.
3. If any target needs that choice, list the affected paths in chat and ask for another destination or permission to replace the named files. **End the turn before creating directories, detail files or an index.** After the reply, resolve the complete set again. A confirmed destination alone authorizes no replacement of manually written or edited files.

## Save and resume

Use the first line `<!-- code-handover generated sha256:<digest> -->` on generated files when hashing is available. Compute the lowercase SHA-256 hex digest of the UTF-8 body after the marker line, normalizing CRLF to LF and preserving the final newline exactly as written. This also allows verification of existing generated notes. If hashing is unavailable, identify newly written files as requiring confirmation on future updates.

After all targets are cleared, save the selected detail notes and then the merged index. If a target changed since inspection, stop before overwriting it and report the affected paths. If writing is interrupted, report which writes succeeded and which are outstanding. On retry, recheck existing files and reuse completed detail paths. Confirm that index links resolve and report the actual saved locations.
