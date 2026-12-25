// npm install && npm run build  ->  saboot/api/static
import { build } from "esbuild";
import { copyFileSync, readFileSync, writeFileSync, mkdirSync } from "node:fs";
const out = "../saboot/api/static/", mod = "node_modules/", font = mod + "@fontsource-variable/anek-devanagari/";
mkdirSync(out, { recursive: true });
await build({ entryPoints: ["src/scene.js"], bundle: true, minify: true, format: "esm", target: "es2022", outfile: out + "scene.js", loader: { ".glb": "binary" }, legalComments: "none" });
for (const [s, axis] of [["latin", "standard"], ["latin-ext", "standard"], ["devanagari", "wght"]]) copyFileSync(`${font}files/anek-devanagari-${s}-${axis}-normal.woff2`, `${out}anek-${s}.woff2`);
const parts = [["three.js", mod + "three/LICENSE"], ["Generic hand model, WebXR Input Profiles", "src/HANDS_LICENSE.md"], ["Anek Devanagari", font + "LICENSE"]];
writeFileSync(out + "LICENSES.txt", parts.map(([n, f]) => `${n}\n\n${readFileSync(f, "utf8").replaceAll("\r", "").trim()}\n`).join("\n----\n\n"));
