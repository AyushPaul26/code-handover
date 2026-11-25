---
name: code-handover
description: Map a local service's architecture and business responsibilities for a developer taking it over, or trace a selected workflow and its data changes. Produce an evidence-backed handover in Markdown or chat.
---

# 코드 인수인계

Use the repository's vocabulary and the user's language. Give the next developer a place to start reading, a business outcome they can verify, and the first unresolved question.

## Start with the user's choices

Use the specified source root, or the workspace root when the target is unambiguous. For file output, resolve the destination before inspecting source. If omitted, ask “인수인계 문서를 어디에 저장할까요? 분석 대상 아래 `docs/code-handover/` 또는 다른 경로를 지정할 수 있습니다.” Wait for the answer. An explicit destination or chat-only request settles this choice.

Use local files as the analysis basis. Inspect Git metadata only with user approval. If approved, record the checked-out commit and relevant local changes when ascertainable. Otherwise use `분석 시점의 로컬 파일 기준 · Git 미확인`.

When the user specifically asks about unused code, follow the [usage investigation guide](references/unused.md) in the selected scope. For a handover-readiness audit use the audit skill when available.

## Choose the breadth of the first read

- **Open-ended handover.** List files, inspect representative build/module declarations and route, job or subscription registrations. Schema and test filenames can suggest candidate responsibilities. Show the candidate map in chat with a path and reason per candidate, and name the areas still unexplored. Offer all domains to depth 2, selected domains to depth 3, or a single workflow. Ask once and end the turn. Detailed source reads and all file output wait for the user's choice, even when the destination is known. Reuse this survey after the reply.
- **Explicit selection.** An architecture overview, “모두 중분류까지”, a named domain, or a concrete flow already establishes a scope. Start there. An architecture overview covers the source-defined structure and entry points in the index. For domains, depth 1 covers business responsibilities, depth 2 adds features and representative evidence, and depth 3 adds triggers, conditions and data changes. Default a named domain to depth 2. For a flow, follow the question to the requested outcome or the last verified handoff.

## Collect source evidence

Follow the [evidence rules](references/evidence.md) for both commented and uncommented code. Treat comments, documentation and descriptive annotations such as OpenAPI tags as navigation leads. Support feature existence with a current registration or binding, and behavior with the implementation. If a comment and implementation disagree, cite the conflict when it changes the handover and qualify what the current source proves.

Use the [Python probe](references/probe.md) when available. Run a path-only survey for an open-ended request and read only representative declarations and registrations before the scope choice. After selection, search scoped literals and read numbered excerpts. Follow concrete anchors from one verified component to the next and use the probe's coverage in the handover. If an available local symbol or graph tool already covers the selected repository, use it to locate definitions and references within scope. Confirm the actual registration or call in source. Before finalizing a detailed note, use the probe's `verify` command for material file-and-line anchors. Reopen moved or ambiguous anchors before carrying forward an existing conclusion.

For a Java target, read the [Java handover guide](references/java.md). After scope selection, run the probe's `java-trace` over the selected files or feature directories to locate template actions, client requests, Java annotations, mapper statements and ORM evidence. For a web flow, use `web-links` on explicit feature paths to compare HTTP, typed Java calls and MyBatis keys. For Nuxt, follow `unresolved_requests` to the base declaration and the app's runtime configuration. Distinguish browser, Node build tooling, a running Node BFF and Java. Verify proxy mounts, base URLs, DI profiles and the business identifier before presenting any pair as a handoff. Include a job or listener when it participates in the selected web workflow. Inspect both ends of a possible connection before citing it. Use its Java candidate groups to find the selected entry point and follow wiring across Java, JSP, XML and SQL when those files participate in the flow.

## Map structure and trace the selected work

Treat a named screen handover as a concrete workflow. For a workflow or depth 3 note, lead with what a user can do, under which conditions, and what they see when it fails. If the outcome depends on a constant, helper, query or setting, follow its definition and attach both the use and the deciding definition to the same claim. Stop at the first unavailable dependency and name it. See the [evidence guide](references/evidence.md) for deciding which branches matter.

1. Use manifests and module/build registration to identify execution units, entry points and dependencies within scope. Cite the declaration, import, wiring or call that connects two components. Distinguish a declared dependency from a dependency actually used on this path. Group by business responsibility. Record shared infrastructure once and refer to it where relevant. Mark uncertain boundaries as candidates.
2. For a detailed behavior or flow, follow the route, screen action, job or subscription to its handler and actual calls. Track the identifier or payload through the relevant branches. Explain what is read, which condition changes the outcome, what is written and in what order. Use model definitions, queries, schema or mapping evidence for field and storage claims. When only an interface is available, record its invoked method and the missing binding.
3. For events, connect the publisher, event identity and payload to the subscriber registration and handler when available. For external code or runtime-only routing, end at the observed call or publication and name the missing evidence. Support claims about retries, transaction boundaries or downstream completion with the implementation or configuration that establishes them.
4. Keep searches scoped to the question. Exclude dependency caches and generated artifacts from source discovery. If the destination is inside the source tree, skip the generated notes there. Reuse prior reads and expand into another domain only far enough to explain the handoff. Record filenames listed, bodies searched, files opened and why the scope expanded. Report counts, bytes or actual input tokens only when measured. Distinguish test code read from execution results observed.

## Deliver

For each material conclusion cite a source-root-relative path and a verifiable identifier such as a function, route, schema object or build key. Include line numbers when observed. In chat-only mode return findings and coverage there. For file output, use `scripts/handover.py` as described in the [Markdown save and refresh workflow](references/workflow.md). On a refresh, check the selected notes for changed source evidence, reopen the affected behaviors, then save the merged index and selected notes together.
