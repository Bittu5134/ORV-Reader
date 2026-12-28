// Builds static/icons/sprite.svg from the icon names in src/lib/icons/registry.ts.
// Every icon becomes a <symbol id="set--name">, so pages reference it with
// <use href="/icons/sprite.svg#set--name"> instead of inlining the SVG path data.
// Runs automatically before `npm run build` and `npm run dev` (prebuild/predev).
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const registry = readFileSync(
  resolve(root, "src/lib/icons/registry.ts"),
  "utf8",
);
const names = [...registry.matchAll(/"([a-z0-9-]+:[a-z0-9-]+)"/g)].map(
  (m) => m[1],
);
if (names.length === 0) throw new Error("No icon names found in registry.ts");

const setCache = new Map();
function loadSet(set) {
  if (!setCache.has(set)) {
    const file = resolve(root, `node_modules/@iconify-json/${set}/icons.json`);
    setCache.set(set, JSON.parse(readFileSync(file, "utf8")));
  }
  return setCache.get(set);
}

// Resolve an icon (following aliases) into { body, viewBox }.
function resolveIcon(name) {
  const [set, icon] = name.split(":");
  const data = loadSet(set);
  let entry = data.icons[icon];
  let source = data;
  if (!entry && data.aliases?.[icon]) {
    const alias = data.aliases[icon];
    if (alias.rotate || alias.hFlip || alias.vFlip) {
      throw new Error(
        `Alias ${name} uses a transform; not supported by the sprite builder`,
      );
    }
    entry = data.icons[alias.parent];
  }
  if (!entry)
    throw new Error(`Icon "${name}" not found in @iconify-json/${set}`);
  const w = entry.width ?? source.width ?? 24;
  const h = entry.height ?? source.height ?? 24;
  const left = entry.left ?? 0;
  const top = entry.top ?? 0;
  return { body: entry.body, viewBox: `${left} ${top} ${w} ${h}` };
}

const symbols = names.map((name) => {
  const { body, viewBox } = resolveIcon(name);
  const id = name.replace(":", "--");
  return `<symbol id="${id}" viewBox="${viewBox}">${body}</symbol>`;
});

const sprite =
  `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">` +
  symbols.join("") +
  `</svg>\n`;

const outDir = resolve(root, "static/icons");
mkdirSync(outDir, { recursive: true });
writeFileSync(resolve(outDir, "sprite.svg"), sprite);
console.log(
  `[icons] wrote ${names.length} icons to static/icons/sprite.svg (${sprite.length} bytes)`,
);
