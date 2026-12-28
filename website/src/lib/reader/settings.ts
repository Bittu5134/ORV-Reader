// Reader settings: the 13 themes and the rich-text block styles of the old
// orv.pages.dev reader, plus the LOTM-Reader engine's typography options.
// Saved in localStorage "readerSettings". src/app.html applies them before
// first paint (and moves settings saved by the old site), so keep the two in step.

export const THEMES = [
  { id: "dark", label: "Dark", giscus: "dark" },
  { id: "light", label: "Light", giscus: "light" },
  { id: "sepia", label: "Sepia", giscus: "gruvbox_light" },
  { id: "pastel", label: "Pastel", giscus: "light" },
  { id: "midnight", label: "Midnight", giscus: "transparent_dark" },
  { id: "forest", label: "Forest", giscus: "light" },
  { id: "paper", label: "Paper", giscus: "light" },
  { id: "lavender", label: "Lavender", giscus: "catppuccin_latte" },
  { id: "dark-sepia", label: "Dark Sepia", giscus: "gruvbox_dark" },
  { id: "dark-pastel", label: "Dark Pastel", giscus: "catppuccin_frappe" },
  { id: "dark-forest", label: "Dark Forest", giscus: "transparent_dark" },
  { id: "dark-paper", label: "Dark Paper", giscus: "transparent_dark" },
  { id: "dark-lavender", label: "Dark Lavender", giscus: "catppuccin_mocha" },
] as const;

export type ThemeId = (typeof THEMES)[number]["id"];

export function giscusTheme(theme: string): string {
  return THEMES.find((t) => t.id === theme)?.giscus ?? "dark";
}

const FIVE = [
  ["theme1", "Disabled"],
  ["theme2", "Brackets"],
  ["theme3", "Hologram"],
  ["theme4", "Box"],
  ["theme5", "Alert"],
] as const;
const THREE = [
  ["theme1", "Disabled"],
  ["theme2", "Brackets"],
  ["theme3", "Alert"],
] as const;

export type RichTextKey =
  | "system"
  | "window"
  | "constellation"
  | "outergod"
  | "quote"
  | "notice"
  | "box";

/** One select per ORV block (scripts/assets/orv.lua makes the .orv_* blocks). */
export const RICH_TEXT: {
  key: RichTextKey;
  label: string;
  options: readonly (readonly [string, string])[];
  default: string;
}[] = [
  { key: "system", label: "System Message", options: FIVE, default: "theme5" },
  { key: "window", label: "System Window", options: FIVE, default: "theme3" },
  { key: "constellation", label: "Constellation Speech", options: THREE, default: "theme2" },
  { key: "outergod", label: "Outer God Speech", options: THREE, default: "theme2" },
  { key: "quote", label: "Quote", options: THREE, default: "theme2" },
  {
    key: "notice",
    label: "Notice",
    options: [
      ["theme1", "Disabled"],
      ["theme2", "Highlighted"],
      ["theme3", "Alert"],
    ],
    default: "theme2",
  },
  {
    key: "box",
    label: "Generic Box",
    options: [
      ["theme1", "Disabled"],
      ["theme2", "Box"],
    ],
    default: "theme2",
  },
];

export function defaultSettings() {
  return {
    theme: "dark" as string,
    font: "Verdana",
    fontSize: 17,
    fontWeight: 400,
    lineHeight: 1.5,
    textAlign: "left",
    hyphens: false,
    indent: false,
    navbarVisible: true,
    navbarSticky: true,
    showComments: true,
    showBottomBanner: true,
    solidBackground: true,
    showWordCount: true,
    keepAwake: true,
    richText: true,
    rt: Object.fromEntries(RICH_TEXT.map((r) => [r.key, r.default])) as Record<
      RichTextKey,
      string
    >,
  };
}

export type ReaderSettings = ReturnType<typeof defaultSettings>;

/** Saved settings merged over the defaults; unknown themes fall back to Dark. */
export function loadSettings(raw: string | null): ReaderSettings {
  const base = defaultSettings();
  if (!raw) return base;
  try {
    const saved = JSON.parse(raw);
    const merged = { ...base, ...saved, rt: { ...base.rt, ...(saved?.rt ?? {}) } };
    if (!THEMES.some((t) => t.id === merged.theme)) merged.theme = base.theme;
    return merged;
  } catch {
    return base;
  }
}

/** Set the data-rt-* attributes the block styles in reader.css select on. */
export function applyRichText(s: ReaderSettings, root: HTMLElement) {
  for (const { key } of RICH_TEXT) {
    root.setAttribute(`data-rt-${key}`, s.richText ? s.rt[key] : "theme1");
  }
}
