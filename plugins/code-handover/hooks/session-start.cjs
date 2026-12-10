const { readdirSync, statSync } = require("node:fs");
const { basename, isAbsolute, join } = require("node:path");

const INPUT_TIMEOUT_MS = 1000;

// The client reports the session's working folder as JSON on stdin. Fall back to the
// process folder when nothing usable arrives, including a client that never closes stdin.
function sessionFolder(done) {
  if (process.stdin.isTTY) return done(process.cwd());
  let text = "";
  let settled = false;
  const finish = (folder) => {
    if (settled) return;
    settled = true;
    clearTimeout(timer);
    process.stdin.destroy();
    done(folder);
  };
  const timer = setTimeout(() => finish(process.cwd()), INPUT_TIMEOUT_MS);
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => { text += chunk; });
  process.stdin.on("error", () => finish(process.cwd()));
  process.stdin.on("end", () => {
    let folder = process.cwd();
    try {
      const reported = JSON.parse(text).cwd;
      if (typeof reported === "string" && isAbsolute(reported)) folder = reported;
    } catch (error) {
      // Input is optional; the process folder stays in effect.
    }
    finish(folder);
  });
}

function datedRuns(docs, group, prefix) {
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

function announce(cwd) {
  const project = basename(cwd);
  const group = `${project}_code-handover`;
  const prefix = `${project}_`;
  const docs = join(cwd, "docs");

  const folders = [...datedRuns(docs, group, prefix).map((name) => `${group}/${name}`), group, "code-handover"];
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
}

sessionFolder((cwd) => {
  try {
    announce(cwd);
  } catch (error) {
    // The hook only offers a hint; an unreadable docs folder must never disturb the session.
  }
});
