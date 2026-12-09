---
name: handover-review
description: Review a selected workflow, change, or existing code-handover document for incorrect or stale claims about routes, business rules, persistence, and downstream effects.
tags: [handover, code-review, documentation, stale-docs, verification]
---

# 인수인계 리뷰

Review a named workflow, document, or change in the repository the user specified. A request to review a diff, commit, branch, or PR authorizes reading the Git data needed for that target. Otherwise use local files and user-provided evidence. Ask for a target if the available context cannot identify one.

The linked guides and tools are provided by the sibling `code-handover` skill. With this skill installed on its own, check claims against the source directly and use local search for registrations and call sites.

1. Identify the expected behavior from the request or note and read the connected implementation. For a change, follow affected callers, configuration, state transitions and downstream consumers. For a generated note, use the core skill's [changed-evidence check](../code-handover/references/workflow.md#refresh-changed-evidence) to locate claims needing a fresh read. Inspect untracked claims directly.
2. Follow the [evidence rules](../code-handover/references/evidence.md) when comments or existing documents describe code. Use the [analysis probe](../code-handover/references/probe.md) to locate or recheck evidence. Treat route matches and DI implementations as candidates until their registrations and context are verified. Check HTTP method and path, business identifiers, failure conditions, storage writes, and event boundaries where relevant.
3. Prioritize findings that would send the next developer to the wrong entry point or lead them to assume a state change or downstream outcome. For each finding give impact, observed behavior, a source-root-relative path and line or symbol, and the correction. Clearly mark runtime-dependent questions. If no material issue is found, state the scope examined and any verification limit.

Return findings in the user's language. Preserve files during review. Apply changes only when the user requests edits.
