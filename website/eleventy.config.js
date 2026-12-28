import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import * as esbuild from "esbuild";
import postcss from "postcss";
import tailwindcss from "@tailwindcss/postcss";

const OUT = "_site";
const CONTENT_DIR = path.resolve("content"); // chapter fragments from scripts/build_web.py

// asset name -> "/assets/…?v=hash", filled in eleventy.before, read by the `asset` shortcode
const manifest = {};
// small scripts inlined into <head> (no request, runs before first paint)
const inline = {};

function hashOf(buf) {
  return createHash("sha1").update(buf).digest("hex").slice(0, 10);
}

async function buildCss() {
  const input = path.resolve("src/assets/css/main.css");
  const css = fs.readFileSync(input, "utf8");
  const result = await postcss([tailwindcss({ optimize: { minify: true } })]).process(css, { from: input });
  const out = path.join(OUT, "assets/css/main.css");
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, result.css);
  manifest["main.css"] = `/assets/css/main.css?v=${hashOf(result.css)}`;
}

async function buildJs() {
  const entries = ["site", "reader", "gallery"].filter((n) => fs.existsSync(`src/assets/js/${n}.ts`));
  const res = await esbuild.build({
    entryPoints: Object.fromEntries(entries.map((n) => [n, `src/assets/js/${n}.ts`])),
    outdir: path.join(OUT, "assets/js"),
    bundle: true,
    format: "esm",
    splitting: true,
    minify: true,
    target: "es2022",
    write: true,
    metafile: true,
    legalComments: "none",
  });
  const boot = await esbuild.build({
    entryPoints: ["src/assets/js/boot.ts"],
    bundle: true,
    format: "iife",
    minify: true,
    target: "es2020",
    write: false,
    legalComments: "none",
  });
  inline.boot = boot.outputFiles[0].text.trim();
  for (const [file, info] of Object.entries(res.metafile.outputs)) {
    if (!info.entryPoint) continue;
    const name = path.basename(file);
    manifest[name] = `/assets/js/${name}?v=${hashOf(fs.readFileSync(file))}`;
  }
}

export default function (eleventyConfig) {
  eleventyConfig.setQuietMode(true);

  // ---------- static files ----------
  eleventyConfig.addPassthroughCopy({ "src/static": "/" });
  eleventyConfig.addPassthroughCopy({ "src/assets/fonts": "assets/fonts" });
  eleventyConfig.addPassthroughCopy({ "src/assets/img": "assets/img" });
  // Optimised illustrations live at the repo root (shared with the EPUB build)
  eleventyConfig.addPassthroughCopy({ "../images": "assets/images" });
  // Gallery thumbnails written by scripts/build_gallery.py
  eleventyConfig.addPassthroughCopy({ thumbs: "assets/thumbs" });
  eleventyConfig.setServerPassthroughCopyBehavior("passthrough");

  // ---------- css / js ----------
  eleventyConfig.on("eleventy.before", async () => {
    await Promise.all([buildCss(), buildJs()]);
  });
  eleventyConfig.addWatchTarget("src/assets/css/");
  eleventyConfig.addWatchTarget("src/assets/js/");
  eleventyConfig.addWatchTarget("content/");

  eleventyConfig.addShortcode("asset", (name) => {
    if (!manifest[name]) throw new Error(`unknown asset: ${name}`);
    return manifest[name];
  });
  eleventyConfig.addShortcode("inlineScript", (name) => {
    if (!inline[name]) throw new Error(`unknown inline script: ${name}`);
    return `<script>${inline[name].replace(/<\/script/gi, "<\\/script")}</script>`;
  });

  // ---------- content helpers ----------
  const fragmentCache = new Map();
  eleventyConfig.addFilter("fragment", (p) => {
    if (!fragmentCache.has(p)) {
      fragmentCache.set(p, fs.readFileSync(path.join(CONTENT_DIR, p), "utf8"));
    }
    return fragmentCache.get(p);
  });
  eleventyConfig.on("eleventy.beforeWatch", () => fragmentCache.clear());

  eleventyConfig.addFilter("json", (v) => JSON.stringify(v));
  // JSON safe to inline in <script type="application/json">
  eleventyConfig.addFilter("jsonScript", (v) =>
    JSON.stringify(v).replace(/</g, "\\u003c").replace(new RegExp("[\\u2028\\u2029]", "g"), (c) => `\\u${c.charCodeAt(0).toString(16)}`),
  );
  eleventyConfig.addFilter("number", (n) => Number(n).toLocaleString("en-US"));
  eleventyConfig.addFilter("capitalize1", (s) => (s ? s[0].toUpperCase() + s.slice(1) : s));
  eleventyConfig.addFilter("readingMinutes", (words) => Math.max(1, Math.round(words / 230)));

  return {
    dir: { input: "src", output: OUT, includes: "_includes", data: "_data" },
    templateFormats: ["njk", "md", "11ty.js"],
    htmlTemplateEngine: "njk",
  };
}
