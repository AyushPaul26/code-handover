# Markdown layout and update rules

## Choose a document directory

- Use the exact directory when the user provides one. Resolve relative paths against the source root unless the user specified another base.
- When the user provides only a parent directory, use `<parent>/<project>_code-handover/`, with the name of the source directory as `<project>`. The repository-local suggestion uses `docs/` as the parent. If that suggestion has no index and `docs/code-handover/index.md` already exists, reuse the existing directory.
- Refreshes use the same project directory and stable filenames. For an explicitly separate validation run, put `index.md`, the detail notes and their referenced images directly under `<project>_code-handover/<project>_YYYYMMDDHHmmss/`. Use local time. Keep development diagnostics in a separate location.

Run `python handover.py destination --root <source> [--parent <directory>]` to resolve the suggested location. For a validation snapshot add `--snapshot --parent <validation-root>`. Keep the returned paths together for that run, including retries. The resolver creates no files. Existing explicit paths still go directly into `--output` for `inspect`, `save` or `check`.

## Handover documents

Use the [document standard](document-standard.md) to decide which notes and diagrams the selected scope needs.

- Lead `index.md` with the service's purpose, who uses it and what they get. Describe the role of each confirmed execution unit and the main path from input or data production to consumer. When the user selected one workflow, give brief project context from existing verified declarations and link to the detailed workflow. Mark the scope of deeper investigation. Present roles and relationships in a short table or diagram when they make the structure easier to grasp. Put date, source basis, mode, scope, language and destination under coverage. Depth 1 or an architecture overview needs only the index.
- For new output folders, keep `index.md` at the root and place all supporting files below `details/`. Use a stable lowercase kebab-case filename per domain and a heading per feature. At depth 2, give its purpose, entry point and representative evidence. At depth 3, explain the trigger, branches, identifiers and state changes. Use `details/flows/<workflow>.md` for a cross-domain flow and keep calls and events in execution order. When refreshing existing documents, reuse the paths already linked in their index.
- For a workflow, show the essential steps in execution order. Give each cross-component handoff a caller or publisher, receiver or destination, data passed, and source evidence. Label a missing receiver as unverified at that step. Use a short table, or a Mermaid diagram when branching or several handoffs benefit from it.
- Lead a detail note with the business answer and the first symbol to investigate. Follow the fixed section order in the document standard. Cite code with source-relative path, line and symbol as text. Link only to handover documents or images inside the output folder.
- In a feature entry, cite a registration or binding for the entry point and a call, branch, query or mapping for any claim about its behavior. Use the [evidence rules](evidence.md) to handle conflicting notes and code. Keep unresolved behavior distinct from confirmed registrations.
- Summarize coverage for this run, distinguishing candidate filenames, content searches and opened files. On a partial rerun, keep existing valid links to unselected notes and distinguish those earlier notes from the current analysis.

Write headings, table rows and link labels in terms of tasks, data and outcomes. Explain every connection in the main text before citing it. Use a small set of descriptive links for decisive evidence, with more granular source anchors in the saved claims. Before delivery, read only the headings, summary and table or diagram. They should explain what the service does, which components participate and what result the selected workflow produces. Move technical detail under the relevant step when it helps answer a design, maintenance or troubleshooting question.

For a repository-wide handover, compare the index against the initial component map. Put sibling applications at the same level in the index. Distinguish subprocesses from shared libraries and use one row per responsibility when a single build tree contains several processes. Label the components with representative flows and any remaining coverage gaps.

## Before the first write

With Python available, use the packaged writer for all file output. Keep the plan in memory or a temporary UTF-8 JSON file outside the destination. First run `python handover.py --output <destination> inspect index.md <selected-notes...>` from the skill's scripts directory. For each existing target copy its raw-file `revision` into the plan as `previous` when you read the version you intend to update. Re-read and merge when the saved revision has changed.

For standard Markdown pass a template and every section value. The following plan uses the Korean index template. Additional documents use the corresponding template variables.

An unchanged, previously generated index can be replayed with its earlier section set. When revising it, supply `business_map` and `stack` alongside the other index fields.

```json
{
  "documents": {
    "index.md": {
      "template": "index",
      "sections": {
        "title": "상품 프로젝트 인수인계",
        "overview": "상품을 조회하는 API다.",
        "business_map": "상품 조회로 판매 중인 상품 정보를 얻는다. 담당 구성은 상품 API이며 아래 읽기 순서에서 라우트 등록을 확인한다.",
        "structure": "요청은 상품 라우트로 들어간다.",
        "stack": "상품 API는 JavaScript로 작성했다. 런타임 버전을 지정한 선언은 확인 범위에 없다.",
        "navigation": "상품 조회의 진입점은 `routes.js:1`의 `register`다.",
        "first_checks": "요청의 경로와 HTTP 메서드를 확인한다.",
        "coverage": "로컬 라우트 선언을 확인했다."
      },
      "claims": {
        "상품 조회 경로": [
          {"path": "routes.js", "line": 1, "text": "register(\"/items\");"}
        ]
      }
    }
  }
}
```

For each material behavior, give a stable claim name and the exact complete lines you reviewed, without an extra newline after the last line. Include separate spans for related routing, branches, calls, queries or configuration. Make the block wide enough to capture changes that can alter the claim. The writer stores source locations and fingerprints in per-user state. A navigation-only index may omit claims.

Track a policy at its use site and in the files that define it. Before saving, ask which claim would become stale if only a threshold, allowed set, error mapping or query boundary changed. Attach that declaration to every affected claim (including a policy repeated in the index), or keep the policy in one detail note and link to it from the index.

1. Work out the complete set of paths in memory, including `index.md` and every selected detail note. Consult the existing index for the same domain or flow so a rerun reuses its path. A path already assigned to another scope needs a distinct filename. Preserve unselected notes.
2. Inspect every intended target. A new path can be created. An existing file can be refreshed automatically when its contents match the recorded revision or a valid legacy marker. Edited or manual files require a user choice.
3. If any target needs that choice, list the affected paths in chat and ask for another destination or permission to replace the named files. **End the turn before creating directories, detail files or an index.** After the reply, resolve the complete set again. A confirmed destination alone authorizes no replacement of manually written or edited files.

## Save and resume

Write only the readable Markdown. The Python writer keeps fingerprints and evidence metadata in per-user state outside the handover directory. Existing notes with valid embedded metadata switch to clean Markdown on their next save. A copied note without its local state is treated as manual. In the Python-free fallback, document updates require confirmation when ownership cannot be verified.

Run `python handover.py --output <destination> save --root <source> --plan <plan.json>` (or pass the JSON through UTF-8 stdin). Link each selected note from the merged index and retain links to earlier notes. Use inline code for source citations and relative Markdown links for notes and SVG or PNG images. The writer checks links before publication and rejects links that leave the output folder. Check section anchors when adding them. Older plans can still provide `body`; remove outgoing links from old notes when refreshing them.

The writer validates the full plan before publishing, skips identical documents and publishes the index last. A conflict reports the affected names and current revisions. Only after explicit approval to replace a specific manual file, pass its revision and `--replace <name>`. On interruption use `written` and `pending`, then inspect the current revisions and retry. Each file is published individually. If Python is unavailable, follow the same inspection, collision and index-last rules manually and record that fingerprint checks were unavailable.

## Refresh changed evidence

Before handing over files, run `python handover.py --output <destination> validate`. This checks the published index and linked notes, local file links, Markdown heading anchors, return links and basic image format. It needs only the document folder and exits nonzero for a delivery issue. Use links to plain Markdown headings for portable section navigation. Open the referenced diagrams to check text, arrows and labels. The source-based `check` below answers a separate question about recorded evidence.

Run `python handover.py --output <destination> check --root <source> [notes...]`. An explicit note list checks just those notes. The default reads the index and the notes it links. Read `note_issues` as well as `review`. Older notes without fingerprints are `untracked`; establish their first baseline by reading the supporting code. An edited index needs inspection before using it to discover notes.

Reopen the changed span, or relocate a moved or ambiguous span, then follow the affected call, condition or query far enough to verify its meaning. Update the statement and its reviewed excerpts in the same save. When submitting a tracked note, supply the full set of its claims. You may reuse its identical visible body without resubmitting claims to preserve the previous baseline. The check reads each referenced source file once per run. It detects changes to recorded spans; new callers, new features and configuration outside those spans require discovery.
