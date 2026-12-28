// Gallery query model: one search string drives every filter on the page.
// Parsing, matching, facet counts, sorting and paging. No runtime imports, so
// it can be checked directly with node's type stripping.

import type { ArtKind, GalleryCategory, GalleryItem } from "./types";

export interface Entry extends GalleryItem {
  volId: string;
  volNumber: number;
  volLabel: string;
  volRoman: string;
}

export type Field = "kind" | "vol" | "cat" | "char" | "artist" | "tag" | "word";

export interface Clause {
  field: Field;
  value: string;
  /** Prefixed with "-" in the query: excludes matches. */
  neg: boolean;
}

export type SortMode = "volume" | "artist" | "random";
export const SORT_MODES: readonly SortMode[] = ["volume", "artist", "random"];

const KEYED_FIELDS = ["kind", "vol", "cat", "char", "artist", "tag"] as const;
type KeyedField = (typeof KEYED_FIELDS)[number];

/** A field that holds one value at a time: setting it again replaces the old value. */
const SINGLE_VALUED = new Set<Field>(["kind", "vol", "cat", "artist"]);

export const KIND_VALUES: readonly ArtKind[] = ["official", "fan", "unsorted"];
export const CATEGORY_VALUES: readonly GalleryCategory[] = [
  "scenes",
  "characters",
  "artworks",
  "locations",
  "artifacts",
];

/** "vol3" -> "3" (part 3), anything else -> "extra": the value used in vol: queries. */
export function volIdToKey(volId: string): string {
  return /^vol\d+$/.test(volId) ? volId.replace(/^vol/, "") : "extra";
}

export function volKey(e: Pick<Entry, "volId">): string {
  return volIdToKey(e.volId);
}

export function volDisplay(key: string): string {
  return key === "extra" ? "Extra" : `Part ${key}`;
}

function normalizeValue(field: KeyedField, raw: string): string {
  const s = raw.trim();
  if (field === "tag" || field === "char") return s.toLowerCase().replace(/\s+/g, "_");
  if (field === "artist") return s.replace(/_/g, " ");
  return s.toLowerCase();
}

/**
 * Parses a query such as: kind:fan vol:3 char:kim_dokja -tag:chibi artist:"Some Name" amon
 * Unknown "x:y" tokens are kept as plain words. Duplicates are dropped.
 */
export function parseQuery(q: string): Clause[] {
  const out: Clause[] = [];
  const re = /(-?)(?:([a-z]+):)?(?:"([^"]+)"|(\S+))/gi;
  for (const m of q.matchAll(re)) {
    const neg = m[1] === "-";
    const fieldName = m[2]?.toLowerCase();
    const quoted = m[3];
    const bare = m[4];
    const field =
      fieldName && (KEYED_FIELDS as readonly string[]).includes(fieldName)
        ? (fieldName as KeyedField)
        : null;

    let clause: Clause | null = null;
    if (field) {
      const raw = quoted ?? bare ?? "";
      if (raw.trim()) clause = { field, value: normalizeValue(field, raw), neg };
    } else {
      const text = fieldName
        ? `${fieldName}:${quoted ?? bare ?? ""}`
        : (quoted ?? bare ?? "");
      if (text.trim()) {
        clause = { field: "word", value: text.trim().toLowerCase(), neg };
      }
    }
    if (
      clause &&
      !out.some(
        (c) =>
          c.field === clause.field &&
          c.value === clause.value &&
          c.neg === clause.neg,
      )
    ) {
      out.push(clause);
    }
  }
  return out;
}

/** Writes one clause back to query syntax. */
export function clauseText(c: Clause): string {
  const body = /[\s"]/.test(c.value) ? `"${c.value}"` : c.value;
  const prefix = c.neg ? "-" : "";
  return c.field === "word" ? `${prefix}${body}` : `${prefix}${c.field}:${body}`;
}

export function serializeQuery(clauses: Clause[]): string {
  return clauses.map(clauseText).join(" ");
}

const haystacks = new WeakMap<Entry, string>();

/** Lowercase text that free words are matched against. */
function haystack(e: Entry): string {
  let h = haystacks.get(e);
  if (h === undefined) {
    h = [
      e.caption,
      e.artist,
      e.chapterTitle,
      e.chapterSlug > 0 ? `chapter ${e.chapterSlug}` : "",
      e.volLabel,
      ...e.tags.map((t) => t.replace(/_/g, " ")),
      ...e.characters.map((t) => t.replace(/_/g, " ")),
    ]
      .join(" ")
      .toLowerCase();
    haystacks.set(e, h);
  }
  return h;
}

function clauseHits(e: Entry, c: Clause): boolean {
  switch (c.field) {
    case "kind":
      return e.kind === c.value;
    case "cat":
      return e.category === c.value;
    case "vol":
      return (
        volKey(e) === c.value ||
        e.volId === c.value ||
        e.volRoman.toLowerCase() === c.value
      );
    case "artist":
      return e.artist !== "" && e.artist.toLowerCase() === c.value.toLowerCase();
    case "tag":
      return e.tags.includes(c.value);
    case "char":
      return e.characters.includes(c.value);
    case "word":
      return haystack(e).includes(c.value);
  }
}

/** Entries matching every clause. `exclude` skips one field (used for facet counts). */
export function applyClauses(
  list: Entry[],
  clauses: Clause[],
  exclude?: Field,
): Entry[] {
  const active = clauses.filter((c) => c.field !== exclude);
  if (active.length === 0) return list;
  return list.filter((e) =>
    active.every((c) => clauseHits(e, c) !== c.neg),
  );
}

/**
 * How many entries each value of `field` would match, given every other clause.
 * Counts stay honest: picking kind:fan shows the vol counts that exist within fan art.
 */
export function facetCounts(
  list: Entry[],
  clauses: Clause[],
  field: Field,
  keysOf: (e: Entry) => string[],
): Map<string, number> {
  const counts = new Map<string, number>();
  // A single-valued field counts as if its own choice were cleared (pick another one);
  // tags and characters combine with AND, so their counts narrow within the results.
  const scope = SINGLE_VALUED.has(field) ? applyClauses(list, clauses, field) : applyClauses(list, clauses);
  for (const e of scope) {
    for (const key of new Set(keysOf(e))) {
      if (key) counts.set(key, (counts.get(key) ?? 0) + 1);
    }
  }
  return counts;
}

/** Adds clauses; a single-valued field replaces its old positive value. */
export function addClauses(current: Clause[], incoming: Clause[]): Clause[] {
  let next = current;
  for (const c of incoming) {
    if (next.some((x) => x.field === c.field && x.value === c.value && x.neg === c.neg)) {
      continue;
    }
    if (SINGLE_VALUED.has(c.field) && !c.neg) {
      next = next.filter((x) => x.field !== c.field || x.neg);
    }
    next = [...next, c];
  }
  return next;
}

/** Facet click: adds the value, or removes it when it is already active. */
export function toggleClause(current: Clause[], field: Field, value: string): Clause[] {
  const active = current.some(
    (c) => c.field === field && c.value === value && !c.neg,
  );
  if (active) {
    return current.filter(
      (c) => !(c.field === field && c.value === value && !c.neg),
    );
  }
  return addClauses(current, [{ field, value, neg: false }]);
}

export function clearField(current: Clause[], field: Field): Clause[] {
  return current.filter((c) => c.field !== field);
}

/** Positive values currently set for a field. */
export function activeValues(current: Clause[], field: Field): string[] {
  return current.filter((c) => c.field === field && !c.neg).map((c) => c.value);
}

export function sortEntries(list: Entry[], mode: SortMode, seed: number): Entry[] {
  if (mode === "artist") {
    // Known artists A–Z, unknown last; ties keep volume order (sort is stable)
    return [...list].sort((a, b) => {
      if (Boolean(a.artist) !== Boolean(b.artist)) return a.artist ? -1 : 1;
      return a.artist.localeCompare(b.artist, undefined, { sensitivity: "base" });
    });
  }
  if (mode === "random") {
    return [...list].sort((a, b) => shuffleRank(a.id, seed) - shuffleRank(b.id, seed));
  }
  return list;
}

function shuffleRank(id: string, seed: number): number {
  let h = Math.imul(seed + 0x9e3779b9, 0x85ebca6b) >>> 0;
  for (let i = 0; i < id.length; i++) {
    h = Math.imul(h ^ id.charCodeAt(i), 0x01000193) >>> 0;
  }
  return (h ^ (h >>> 15)) >>> 0;
}

export interface PageWindow {
  pages: number;
  current: number;
  start: number;
  end: number;
}

export function pageWindow(total: number, page: number, size: number): PageWindow {
  const pages = Math.max(1, Math.ceil(total / size));
  const current = Math.min(Math.max(1, page), pages);
  const start = (current - 1) * size;
  return { pages, current, start, end: Math.min(total, start + size) };
}

/** Page buttons with gaps: 1 … 4 5 6 … 12. `"gap"` marks an ellipsis. */
export function pageNumbers(current: number, pages: number): (number | "gap")[] {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const shown = new Set([1, pages, current - 1, current, current + 1]);
  const out: (number | "gap")[] = [];
  let prev = 0;
  for (let p = 1; p <= pages; p++) {
    if (!shown.has(p)) continue;
    if (p - prev > 1) out.push("gap");
    out.push(p);
    prev = p;
  }
  return out;
}

/** Short links such as /gallery#part3, #cont-part7, #cont and #all. */
export function parseLegacyHash(
  raw: string,
): { book: "orv" | "cont" | "side"; vol: string | null } | null {
  const h = raw.replace(/^#/, "").toLowerCase();
  if (!h) return null;
  if (h === "all") return { book: "orv", vol: null };
  if (h === "orv" || h === "cont" || h === "side") return { book: h, vol: null };
  const m = /^(?:(orv|cont|side)-)?(?:vol|part)(\d+)$/.exec(h);
  if (!m) return null;
  return { book: (m[1] ?? "orv") as "orv" | "cont" | "side", vol: m[2] };
}
