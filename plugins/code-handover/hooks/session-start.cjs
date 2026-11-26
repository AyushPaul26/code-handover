const { statSync } = require("node:fs");
const { basename, join } = require("node:path");

const cwd = process.cwd();
const folders = [`${basename(cwd)}_code-handover`, "code-handover"];
const folder = folders.find((name) =>
  statSync(join(cwd, "docs", name, "index.md"), { throwIfNoEntry: false })?.isFile()
);

if (folder) {
  const context = {
    hookSpecificOutput: {
      hookEventName: "SessionStart",
      additionalContext: `A handover index exists at docs/${folder}/index.md. If the user asks about handover or a business workflow, use it as a starting point and verify its claims against current source.`,
    },
  };
  console.log(JSON.stringify(context));
}
