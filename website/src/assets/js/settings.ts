// Reader settings, stored under "orv:reader". The same module is bundled into boot.js, which
// partials/reader-boot.njk inlines in <head> so the page paints with the reader's settings.
import { read, write } from "./lib/store";

/** Style choices per in-novel block, as in the original reader's "Rich Text" settings. */
export const STYLES = {
  system: ["plain", "brackets", "hologram", "box", "alert"],
  window: ["plain", "brackets", "hologram", "box", "alert"],
  constellation: ["plain", "brackets", "alert"],
  outergod: ["plain", "brackets", "alert"],
  quote: ["plain", "brackets", "alert"],
  notice: ["plain", "highlight", "alert"],
} as const;
export type Kind = keyof typeof STYLES;
export const KINDS = Object.keys(STYLES) as Kind[];

export type Settings = {
  theme: string;
  font: string;
  size: number; // px
  lh: number;
  weight: number;
  gap: number; // em between paragraphs
  width: number; // rem, the chapter sheet
  align: "left" | "center" | "right" | "justify";
  indent: boolean;
  hyphens: boolean;
  card: boolean; // solid sheet behind the text
  ornament: boolean;
  rich: boolean; // master switch for block styles
  styles: Record<Kind, string>;
  bar: boolean;
  sticky: boolean;
  progress: boolean;
  banner: boolean;
  comments: boolean;
  wake: boolean;
};

export const DEFAULTS: Settings = {
  theme: "dark",
  font: "Bookerly",
  size: 20,
  lh: 1.6,
  weight: 400,
  gap: 0.9,
  width: 50,
  align: "left",
  indent: false,
  hyphens: false,
  card: true,
  ornament: true,
  rich: true,
  styles: { system: "alert", window: "hologram", constellation: "brackets", outergod: "brackets", quote: "brackets", notice: "highlight" },
  bar: true,
  sticky: false,
  progress: true,
  banner: true,
  comments: true,
  wake: true,
};

const SERIF = ["Bookerly", "EB Garamond", "Crimson Pro", "Alegreya", "Georgia", "Times New Roman"];
const GENERIC = ["system-ui", "serif", "sans-serif", "monospace"];
export function fontStack(font: string): string {
  if (GENERIC.includes(font)) return font;
  const fallback = SERIF.includes(font) ? "Georgia, serif" : font === "Courier New" ? "monospace" : "system-ui, sans-serif";
  return `"${font.replace(/"/g, "")}", ${fallback}`;
}

/** Giscus theme per reader theme (mapping from the original reader). */
export const GISCUS_THEME: Record<string, string> = {
  dark: "dark", starstream: "transparent_dark", midnight: "transparent_dark", light: "light", sepia: "gruvbox_light", pastel: "light",
  forest: "light", paper: "light", lavender: "catppuccin_latte", "dark-sepia": "gruvbox_dark", "dark-pastel": "catppuccin_frappe",
  "dark-forest": "transparent_dark", "dark-paper": "transparent_dark", "dark-lavender": "catppuccin_mocha",
};

export function load(): Settings {
  const s = read<Settings>("reader", { ...DEFAULTS });
  s.styles = { ...DEFAULTS.styles, ...s.styles };
  return s;
}

const onOff = (b: boolean) => (b ? "on" : "off");

export function apply(s: Settings): void {
  const root = document.documentElement;
  const d = root.dataset;
  d.theme = s.theme;
  for (const k of KINDS) d[k] = s.rich ? s.styles[k] : "plain";
  d.card = onOff(s.card);
  d.ornament = onOff(s.ornament);
  d.bar = onOff(s.bar);
  d.sticky = onOff(s.sticky);
  d.progress = onOff(s.progress);
  d.banner = onOff(s.banner);
  d.comments = onOff(s.comments);
  const vars: Record<string, string> = {
    "--r-font": fontStack(s.font),
    "--r-size": `${s.size}px`,
    "--r-lh": String(s.lh),
    "--r-weight": String(s.weight),
    "--r-gap": `${s.gap}em`,
    "--r-width": `${s.width}rem`,
    "--r-align": s.align,
    "--r-indent": s.indent ? "1.5em" : "0",
    "--r-hyphens": s.hyphens ? "auto" : "manual",
  };
  for (const [k, v] of Object.entries(vars)) root.style.setProperty(k, v);
}

/** Wire the settings <form> to the stored settings. `onChange` runs after every change. */
export function bindForm(form: HTMLFormElement, onChange: (s: Settings) => void): void {
  let s = load();
  const el = (name: string) => form.elements.namedItem(name) as HTMLInputElement | HTMLSelectElement | RadioNodeList | null;
  const out = (name: string, text: string) => {
    const o = form.elements.namedItem(`${name}-out`) as HTMLOutputElement | null;
    if (o) o.value = text;
  };
  const BOOL = ["indent", "hyphens", "card", "ornament", "rich", "bar", "sticky", "progress", "banner", "comments", "wake"] as const;
  const NUM = ["size", "lh", "weight", "gap", "width"] as const;

  const sync = () => {
    for (const name of ["theme", "font", "align"] as const) {
      const e = el(name);
      if (e) e.value = s[name];
    }
    for (const name of NUM) {
      const e = el(name);
      if (e) e.value = String(s[name]);
    }
    for (const name of BOOL) {
      const e = el(name) as HTMLInputElement | null;
      if (e) e.checked = s[name];
    }
    for (const k of KINDS) {
      const e = el(`style-${k}`) as HTMLSelectElement | null;
      if (e) {
        e.value = s.styles[k];
        e.disabled = !s.rich;
      }
    }
    const sticky = el("sticky") as HTMLInputElement | null;
    if (sticky) sticky.disabled = !s.bar;
    out("size", `${s.size}px`);
    out("lh", s.lh.toFixed(2));
    out("weight", String(s.weight));
    out("gap", `${s.gap.toFixed(1)}em`);
    out("width", `${s.width * 16}px`);
  };

  const commit = () => {
    write("reader", s);
    apply(s);
    sync();
    onChange(s);
  };

  form.addEventListener("input", (e) => {
    const t = e.target as HTMLInputElement | HTMLSelectElement;
    const name = t.name;
    if (name.startsWith("style-")) s.styles = { ...s.styles, [name.slice(6)]: t.value };
    else if ((BOOL as readonly string[]).includes(name)) (s as Record<string, unknown>)[name] = (t as HTMLInputElement).checked;
    else if ((NUM as readonly string[]).includes(name)) (s as Record<string, unknown>)[name] = Number(t.value);
    else if (name in s) (s as Record<string, unknown>)[name] = t.value;
    else return;
    commit();
  });

  (form.closest("dialog") ?? form).querySelector("[data-reset]")?.addEventListener("click", () => {
    if (!confirm("Reset all reader settings?")) return;
    s = structuredClone(DEFAULTS);
    commit();
  });

  sync();
}
