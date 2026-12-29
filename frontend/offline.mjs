// Package the five self-contained development views without a web server.
import { readFile, writeFile } from "node:fs/promises";
const html = await readFile("dist/index.html", "utf8");
const loadAsset = async (ext) => {
  const path = html.match(new RegExp('"/(assets/[^"]+\\.' + ext + ')"'))?.[1];
  if (!path) throw Error("Missing " + ext + " output");
  return readFile("dist/" + path, "utf8");
};
const script = await loadAsset("js");
let styles = await loadAsset("css");
for (const [url] of styles.matchAll(/\/assets\/[\w-]+\.woff2/g)) {
  const data = await readFile("dist" + url, "base64");
  styles = styles.replaceAll(url, "data:font/woff2;base64," + data);
}
const iconsLicense = (
  await Promise.all(
    [
      "@hugeicons/core-free-icons/LICENSE.md",
      "@hugeicons/react/LICENSE.md",
      "@fontsource-variable/geist/LICENSE",
    ].map((path) => readFile("node_modules/" + path, "utf8")),
  )
).join("\n");
const output = html
  .replace("</head>", () => "<!-- " + iconsLicense + " --></head>")
  .replace(/<script[^>]+><\/script>/, "")
  .replace(
    /<link rel="stylesheet"[^>]+>/,
    () => "<style>" + styles + "</style>",
  )
  .replace(
    "</body>",
    () =>
      '<script type="module">' +
      script.replace(/<\/script/gi, "<\\/script") +
      "</script></body>",
  );
await writeFile("dist/Stratium.html", output);
