// localStorage helpers (all keys are prefixed "orv:").

export function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(`orv:${key}`);
    return raw ? { ...fallback, ...JSON.parse(raw) } : fallback;
  } catch {
    return fallback;
  }
}

export function write(key: string, value: unknown): void {
  try {
    localStorage.setItem(`orv:${key}`, JSON.stringify(value));
  } catch {
    /* storage full or blocked: reading still works */
  }
}

export type LastRead = { url: string; title: string; slug: string; book: string; at: number };

/** Progress per book + the most recent chapter overall. */
export const progress = {
  all: () => read<Record<string, LastRead>>("progress", {}),
  get: (book: string): LastRead | undefined => progress.all()[book],
  latest(): LastRead | undefined {
    return Object.values(progress.all()).sort((a, b) => b.at - a.at)[0];
  },
  set(entry: LastRead) {
    write("progress", { ...progress.all(), [entry.book]: entry });
  },
};

type LegacySettings = {
  theme?: string; font?: string; fontSize?: string; lineHeight?: string; fontWeight?: string; richTextToggle?: boolean;
  systemMsgStyle?: string; systemWindowStyle?: string; constSpeechStyle?: string; outerSpeechStyle?: string; quoteStyle?: string; noticeStyle?: string;
};

/** Old reader option ("theme1"…"theme5") to the new style name, per block kind. */
const LEGACY_STYLE = {
  system: ["plain", "brackets", "hologram", "box", "alert"],
  window: ["plain", "brackets", "hologram", "box", "alert"],
  constellation: ["plain", "brackets", "alert"],
  outergod: ["plain", "brackets", "alert"],
  quote: ["plain", "brackets", "alert"],
  notice: ["plain", "highlight", "alert"],
} as const;

function fromLegacy(o: LegacySettings): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  const num = (v: unknown) => (v == null || v === "" || isNaN(Number(v)) ? null : Number(v));
  if (o.theme) out.theme = o.theme;
  if (o.font) out.font = o.font;
  const size = num(o.fontSize); // old: 30-100, divided by 3 for px
  const px = size ? Math.min(40, Math.max(12, Math.round(size / 3))) : null;
  if (px) out.size = px;
  const lh = num(o.lineHeight); // old: n / 30.625 rem of line box
  if (lh && px) out.lh = Math.min(3, Math.max(1, +((lh / 30.625) * 16 / px).toFixed(2)));
  const w = { lighter: 300, normal: 400, bold: 700, bolder: 800 }[o.fontWeight || ""];
  if (w) out.weight = w;
  if (o.richTextToggle === false) out.rich = false;
  const pick = (kind: keyof typeof LEGACY_STYLE, v?: string) => {
    const i = v ? Number(v.replace("theme", "")) - 1 : -1;
    return LEGACY_STYLE[kind][i];
  };
  const styles: Record<string, string> = {};
  const map: [keyof typeof LEGACY_STYLE, string | undefined][] = [
    ["system", o.systemMsgStyle], ["window", o.systemWindowStyle], ["constellation", o.constSpeechStyle],
    ["outergod", o.outerSpeechStyle], ["quote", o.quoteStyle], ["notice", o.noticeStyle],
  ];
  for (const [kind, v] of map) {
    const style = pick(kind, v);
    if (style) styles[kind] = style;
  }
  if (Object.keys(styles).length) out.styles = styles;
  return out;
}

/**
 * One-time migration from the original reader (orv_reader_state, or the older loose keys).
 * Old "lastread" is a 0-based index into the book's chapter list; chapter number = index + 1.
 */
export function migrateLegacy(): void {
  try {
    if (localStorage.getItem("orv:migrated")) return;
    localStorage.setItem("orv:migrated", "1");
    const state = JSON.parse(localStorage.getItem("orv_reader_state") || "{}");
    const last = state.lastread ?? localStorage.getItem("lastread");
    const type = state.lasttype ?? localStorage.getItem("lasttype");
    if (last != null && type && ["orv", "cont", "side"].includes(type) && !progress.get(type)) {
      const slug = String(Number(last) + 1);
      progress.set({ book: type, slug, url: `/stories/${type}/read/ch_${slug}`, title: `Chapter ${slug}`, at: Date.now() - 1 });
    }
    const old: LegacySettings | undefined = state.settings ?? JSON.parse(localStorage.getItem("settings1") || "null") ?? undefined;
    if (old && !localStorage.getItem("orv:reader")) write("reader", fromLegacy(old));
    if (state.login) write("giscus", { login: true });
  } catch {
    /* ignore corrupt legacy data */
  }
}
