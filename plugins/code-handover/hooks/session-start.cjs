const { existsSync } = require("node:fs");
const { join } = require("node:path");

if (existsSync(join(process.cwd(), "docs", "code-handover", "index.md"))) {
  const context = {
    hookSpecificOutput: {
      hookEventName: "SessionStart",
      additionalContext: "A handover index exists at docs/code-handover/index.md. If the user asks about handover or a business workflow, use it as a starting point and verify its claims against current source.",
    },
  };
  console.log(JSON.stringify(context));
}
