import fs from "node:fs";
import zlib from "node:zlib";

const sourceBundle = "Тон·лаб - вайрфреймы (standalone).html";
const output = "Тон·лаб - динамический standalone.html";
const sourceFiles = ["tweaks-panel.jsx", "shared.jsx", "screens1.jsx", "screens2.jsx", "app.jsx"];

const packed = fs.readFileSync(sourceBundle, "utf8");
const manifestMatch = packed.match(/<script type="__bundler\/manifest">\s*(\{.*?\})\s*<\/script>/s);
if (!manifestMatch) throw new Error(`Не найден manifest в ${sourceBundle}`);

const manifest = JSON.parse(manifestMatch[1]);
const unpack = (uuid) => {
  const entry = manifest[uuid];
  if (!entry) throw new Error(`Ресурс ${uuid} отсутствует в manifest`);
  const bytes = Buffer.from(entry.data, "base64");
  return entry.compressed ? zlib.gunzipSync(bytes) : bytes;
};

const resources = Object.entries(manifest).map(([uuid, entry]) => ({
  uuid,
  mime: entry.mime,
  bytes: unpack(uuid),
}));
const scripts = resources.filter((entry) => entry.mime.includes("javascript") || entry.mime === "text/jsx");
const findScript = (marker) => {
  const entry = scripts.find((item) => item.bytes.toString("utf8", 0, 240).includes(marker));
  if (!entry) throw new Error(`Не найдена библиотека: ${marker}`);
  return entry.bytes.toString("utf8");
};

const react = findScript("react.development.js");
const reactDom = findScript("react-dom.development.js");
const babel = scripts.find((entry) => entry.bytes.length > 2_000_000)?.bytes.toString("utf8");
if (!babel) throw new Error("Не найдена локальная копия Babel");

const fonts = resources.filter((entry) => entry.mime === "font/woff2");
const bySize = (size) => {
  const font = fonts.find((entry) => entry.bytes.length === size);
  if (!font) throw new Error(`Не найден шрифт размером ${size}`);
  return `data:font/woff2;base64,${font.bytes.toString("base64")}`;
};

const fontCss = `
@font-face { font-family: 'Caveat'; font-style: normal; font-weight: 500 700; font-display: swap; src: url("${bySize(77216)}") format('woff2'); }
@font-face { font-family: 'Jost'; font-style: normal; font-weight: 400 600; font-display: swap; src: url("${bySize(10140)}") format('woff2'); }
`;
const css = fs.readFileSync("wireframe.css", "utf8")
  .split("\n")
  .filter((line) => !line.trimStart().startsWith("@import "))
  .join("\n");
const escapeScript = (text) => text.replaceAll("</script", "<\\/script");
const appScripts = sourceFiles.map((file) => (
  `<script type="text/babel" data-presets="env,react">\n${escapeScript(fs.readFileSync(file, "utf8"))}\n</script>`
)).join("\n");

const html = `<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Тон·лаб — динамический прототип</title>
  <style>${fontCss}\n${css}</style>
</head>
<body>
  <div id="root"></div>
  <script>${escapeScript(react)}</script>
  <script>${escapeScript(reactDom)}</script>
  <script>${escapeScript(babel)}</script>
  ${appScripts}
</body>
</html>
`;

fs.writeFileSync(output, html);
console.log(`${output}: ${Math.round(Buffer.byteLength(html) / 1024)} КБ`);
