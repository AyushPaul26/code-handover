---
name: handover-audit
description: Audit a service's handover readiness by mapping ownership, important entry points, documentation coverage, potentially unused Java code, and unresolved business or runtime boundaries across the repository.
tags: [handover, audit, documentation, dead-code, onboarding]
---

# 인수인계 감사

Audit the scope requested by the user. For a repository-wide audit, survey architecture and business responsibilities, then sample representative workflows where incorrect documentation would impede the next developer. Access Git metadata only when approved.

The linked guides and tools are provided by the sibling `code-handover` skill. With this skill installed on its own, use local search to inventory entry points and trace registrations and calls in source.

1. Follow the [evidence rules](../code-handover/references/evidence.md) when comments or existing documents describe code. Use the [analysis probe](../code-handover/references/probe.md) to locate manifests, route registrations, jobs, listeners, schema and tests. Inventory existing handover notes. Cite a representative source for each observed business area and mark uncertain ownership.
2. Compare the notes with source for the sampled paths. Follow a selected Java web path from its entry point to the relevant persistence or event boundary with the [Java guide](../code-handover/references/java.md). Record which domains and workflows were sampled and where stronger evidence depends on deployment config, another repository, or a test.
3. Rank handover gaps by impact. Include the business question a successor could not answer, a path and symbol supporting the observation, and the next evidence to collect or document. Distinguish undocumented behavior, stale claims and unclear ownership.

When auditing unused code, use the [usage investigation guide](../code-handover/references/unused.md) and run `unused-java` on the selected Java source scope when the probe is available. Check references and relevant dynamic entry points before reporting a candidate. For a broad audit, include a bounded sample of unused-code checks when it helps the handover. Report findings within the examined scope and keep source intact during the audit.

Return the result in the user's language. If the user asks to save an audit, confirm the destination when missing before reading source and protect existing files with the [output rules](../code-handover/references/workflow.md).
