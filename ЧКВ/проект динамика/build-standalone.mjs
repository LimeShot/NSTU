import fs from "node:fs";
import zlib from "node:zlib";

const output = "Тон·лаб - вайрфреймы (standalone).html";
const base = process.argv[2] || output;
const source = fs.readFileSync(base, "utf8");

function scriptBody(type) {
  const open = `<script type="${type}">`;
  const start = source.indexOf(open);
  if (start < 0) throw new Error(`Не найден блок ${type}`);
  const bodyStart = start + open.length;
  const end = source.indexOf("</script>", bodyStart);
  return { open, start, bodyStart, end, body: source.slice(bodyStart, end).trim() };
}

const manifestBlock = scriptBody("__bundler/manifest");
const templateBlock = scriptBody("__bundler/template");
const manifest = JSON.parse(manifestBlock.body);
let template = JSON.parse(templateBlock.body);

const ids = {
  tweaks: "316494f3-b5f1-49be-b72a-67bc9321377b",
  shared: "2dfffb40-f24d-4ca0-a0de-c784617f3355",
  store: "8c972edf-8c2a-47ce-9018-tonlabstore02",
  screens1: "f612cd31-6f1a-405e-bc56-ac0a8359b766",
  screens2: "ea0ed71e-4879-4e5f-b099-16fd32a63055",
  app: "a4cf7fab-f44c-49a2-8c07-a3c1ee6995d9",
};

function setAsset(id, file) {
  const bytes = fs.readFileSync(file);
  manifest[id] = {
    mime: "text/javascript",
    compressed: true,
    data: zlib.gzipSync(bytes, { level: 9 }).toString("base64"),
  };
}

setAsset(ids.tweaks, "tweaks-panel.jsx");
setAsset(ids.shared, "shared.jsx");
setAsset(ids.store, "store.jsx");
setAsset(ids.screens1, "screens1.jsx");
setAsset(ids.screens2, "screens2.jsx");
setAsset(ids.app, "app.jsx");

const css = fs.readFileSync("wireframe.css", "utf8").replace(/^@import[^\n]+\n+/, "");
const cssStart = template.indexOf(":root {");
const cssEnd = template.indexOf("</style>", cssStart);
if (cssStart < 0 || cssEnd < 0) throw new Error("Не найден встроенный CSS");
template = template.slice(0, cssStart) + css + "\n" + template.slice(cssEnd);

const babelScripts = [
  ids.tweaks, ids.shared, ids.store, ids.screens1, ids.screens2, ids.app,
].map((id) => `  <script type="text/babel" src="${id}"></script>`).join("\n");

const scriptPattern = /(?:\s*<script type="text\/babel" src="[^"]+"><\/script>)+/;
if (!scriptPattern.test(template)) throw new Error("Не найден блок JSX-скриптов");
template = template.replace(scriptPattern, `\n${babelScripts}`);

let result = source;
result = result.slice(0, manifestBlock.bodyStart) + "\n" + JSON.stringify(manifest) + "\n  " + result.slice(manifestBlock.end);

const refreshedTemplate = (() => {
  const open = '<script type="__bundler/template">';
  const start = result.indexOf(open);
  const bodyStart = start + open.length;
  const end = result.indexOf("</script>", bodyStart);
  return { bodyStart, end };
})();
const safeTemplateJson = JSON.stringify(template).replace(/<\/script/gi, "<\\u002Fscript");
result = result.slice(0, refreshedTemplate.bodyStart) + "\n" + safeTemplateJson + "\n  " + result.slice(refreshedTemplate.end);

fs.writeFileSync(output, result);
console.log(`Собран ${output} (${(result.length / 1024 / 1024).toFixed(2)} МБ)`);
