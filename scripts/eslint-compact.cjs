// ESLint formatter: one line per problem, no padding or rule docs.
// Used by scripts/check.sh to keep agent-facing output short.
module.exports = (results) =>
  results
    .flatMap((r) =>
      r.messages.map((m) => {
        const file = r.filePath.replace(process.cwd() + "/", "");
        const rule = m.ruleId ? ` [${m.ruleId}]` : "";
        const msg = m.message.split("\n")[0];
        return `${file}:${m.line}:${m.column} ${msg}${rule}`;
      })
    )
    .join("\n");
