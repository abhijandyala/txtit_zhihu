// Checks the English / 中文 dictionaries against the code:
//   node scripts/check-i18n.js
// - every t("key") / translate(lang, "key") used in src/ exists in both en and zh
// - every key in en is also in zh (and the other way round)
// - template keys like t(`calls.outcome.${k}`) are checked against the prefix
// Exit code 1 when anything is missing.
const fs = require("fs");
const path = require("path");
const parser = require("@babel/parser");

const SRC = path.join(__dirname, "..", "src");
const LOCALES = path.join(SRC, "i18n", "locales");

function objectKeys(file, name) {
  const ast = parser.parse(fs.readFileSync(file, "utf8"), { sourceType: "module", plugins: ["jsx"] });
  const keys = new Map();
  for (const node of ast.program.body) {
    if (node.type !== "VariableDeclaration") continue;
    for (const d of node.declarations) {
      if (d.id.name !== name || d.init?.type !== "ObjectExpression") continue;
      for (const p of d.init.properties) {
        const k = p.key.type === "StringLiteral" ? p.key.value : p.key.name;
        const v = p.value.type === "StringLiteral" ? p.value.value : p.value.type === "TemplateLiteral" ? "`…`" : "?";
        keys.set(k, v);
      }
    }
  }
  return keys;
}

const en = new Map();
const zh = new Map();
for (const f of fs.readdirSync(LOCALES).filter((f) => f.endsWith(".js") && f !== "index.js")) {
  for (const [k, v] of objectKeys(path.join(LOCALES, f), "en")) en.set(k, v);
  for (const [k, v] of objectKeys(path.join(LOCALES, f), "zh")) zh.set(k, v);
}

function walk(dir, out = []) {
  for (const f of fs.readdirSync(dir)) {
    const p = path.join(dir, f);
    if (fs.statSync(p).isDirectory()) {
      if (!p.includes(path.join("components", "ui")) && !p.includes(path.join("i18n", "locales"))) walk(p, out);
    } else if (/\.(js|jsx)$/.test(f) && p !== path.join(SRC, "i18n", "index.js")) out.push(p); // index.js: examples in comments
  }
  return out;
}

const used = new Map(); // key -> file
const prefixes = new Map();
for (const file of walk(SRC)) {
  const text = fs.readFileSync(file, "utf8");
  for (const m of text.matchAll(/\b(?:t|translate\([^,]+,)\s*\(?\s*["']([a-z][\w.-]*\.[\w.-]+)["']/g)) used.set(m[1], path.relative(SRC, file));
  for (const m of text.matchAll(/\bt\(\s*`([a-z][\w.]*\.)\$\{/g)) prefixes.set(m[1], path.relative(SRC, file));
}

const problems = [];
for (const [k, f] of used) {
  if (!en.has(k)) problems.push(`missing in en: ${k}  (${f})`);
  if (!zh.has(k)) problems.push(`missing in zh: ${k}  (${f})`);
}
for (const [p, f] of prefixes) {
  if (![...en.keys()].some((k) => k.startsWith(p))) problems.push(`no keys for template prefix ${p}*  (${f})`);
}
for (const k of en.keys()) if (!zh.has(k)) problems.push(`en key without zh: ${k}`);
for (const k of zh.keys()) if (!en.has(k)) problems.push(`zh key without en: ${k}`);
const untranslated = [...zh].filter(([k, v]) => v === en.get(k) && /[a-z]{4,}/i.test(v) && !/^(Bridge|Obsidian|Zhihu|OK|AI|EN|English|PSE|CE|RoHS|Twilio)/.test(v));

console.log(`${en.size} English keys, ${zh.size} Chinese keys, ${used.size} keys used in code, ${prefixes.size} template prefixes`);
if (untranslated.length) console.log(`zh same as en (check these): ${untranslated.map(([k]) => k).join(", ")}`);
if (problems.length) {
  console.log(problems.join("\n"));
  process.exit(1);
}
console.log("i18n OK");
