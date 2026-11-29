const { readdirSync, statSync } = require("node:fs");
const { basename, join } = require("node:path");

const cwd = process.cwd();
const project = basename(cwd);
const group = `${project}_code-handover`;
const prefix = `${project}_`;
const docs = join(cwd, "docs");

function datedRuns() {
  try {
    return readdirSync(join(docs, group), { withFileTypes: true })
      .filter((item) =>
        item.isDirectory() && item.name.startsWith(prefix) && /^\d{14}$/.test(item.name.slice(prefix.length))
      )
      .map((item) => item.name)
      .sort()
      .reverse();
  } catch (error) {
    if (error.code === "ENOENT" || error.code === "ENOTDIR") return [];
    throw error;
  }
}

const folders = [...datedRuns().map((name) => `${group}/${name}`), group, "code-handover"];
const folder = folders.find((name) =>
  statSync(join(docs, name, "index.md"), { throwIfNoEntry: false })?.isFile()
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
