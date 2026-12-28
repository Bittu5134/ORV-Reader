export type ArtKind = "official" | "fan" | "unsorted";

export type GalleryCategory =
  "scenes" | "characters" | "artworks" | "locations" | "artifacts";

export interface GalleryItem {
  id: string;
  src: string;
  caption: string;
  category: GalleryCategory;
  chapterSlug: number;
  chapterTitle: string;
  width: number;
  height: number;
  spoiler: boolean;
  /** Web-only art (not a chapter illustration). Shown with a web-only badge; never in the EPUB. Canon-ness is the non_canon tag. */
  misc?: boolean;
  /** Who made it: the official publisher/author art, community fan art, or not yet classified. */
  kind: ArtKind;
  /** Artist credit. Empty when unknown; never guessed. */
  artist: string;
  /** Link to the original post or page, when known. */
  source: string;
  /** Characters shown, as slugs (e.g. "kim_dokja"). Names are in GalleryBook.characters. */
  characters: string[];
  /** Tags from TAGS (e.g. "non_canon", "promo", "chibi"). */
  tags: string[];
}

export interface GalleryVolume {
  id: string;
  number: number;
  roman: string;
  label: string;
  title: string;
  cover: string;
  chapterRange: [number, number];
  items: GalleryItem[];
}

export type GalleryBookId = "orv" | "cont" | "side";

export interface GalleryBook {
  id: GalleryBookId;
  shortTitle: string;
  title: string;
  cover?: string;
  /** Display name for every character slug used by this book's items. */
  characters: Record<string, string>;
  volumes: GalleryVolume[];
}

export interface GalleryData {
  books: Partial<Record<GalleryBookId, GalleryBook>>;
}

export interface CategoryMeta {
  id: GalleryCategory;
  label: string;
  icon: string;
  badgeClass: string;
}

export const CATEGORY_LIST: CategoryMeta[] = [
  {
    id: "scenes",
    label: "Scenes",
    icon: "material-symbols:auto-stories-outline-rounded",
    badgeClass: "badge-primary",
  },
  {
    id: "characters",
    label: "Portraits",
    icon: "material-symbols:person-outline-rounded",
    badgeClass: "badge-secondary",
  },
  {
    id: "artworks",
    label: "Standalone art",
    icon: "material-symbols:palette-outline",
    badgeClass: "badge-accent",
  },
  {
    id: "locations",
    label: "Locations",
    icon: "material-symbols:landscape-outline-rounded",
    badgeClass: "badge-info",
  },
  {
    id: "artifacts",
    label: "Artifacts",
    icon: "material-symbols:auto-awesome-outline-rounded",
    badgeClass: "badge-success",
  },
];

export const CATEGORY_MAP: Record<GalleryCategory, CategoryMeta> =
  Object.fromEntries(CATEGORY_LIST.map((cat) => [cat.id, cat])) as Record<
    GalleryCategory,
    CategoryMeta
  >;

export interface KindMeta {
  id: ArtKind;
  label: string;
  badgeClass: string;
}

export const KIND_LIST: KindMeta[] = [
  { id: "official", label: "Official", badgeClass: "badge-info" },
  { id: "fan", label: "Fan Art", badgeClass: "badge-secondary" },
  { id: "unsorted", label: "Unverified", badgeClass: "badge-ghost" },
];

export const KIND_MAP: Record<ArtKind, KindMeta> = Object.fromEntries(
  KIND_LIST.map((k) => [k.id, k]),
) as Record<ArtKind, KindMeta>;

/** The tags the gallery uses. Anything else in images/image_context.json "art" blocks fails the build. */
export const TAGS: Record<string, string> = {
  non_canon: "Non-canon",
  promo: "Promo",
  concept_art: "Concept art",
  cover: "Cover",
  tribute: "Tribute",
  alternate: "Alternate version",
  ship: "Ship art",
  chibi: "Chibi",
  comic: "Comic",
  meme: "Meme",
  sketch: "Sketch",
  monochrome: "Black & white",
  crossover: "Crossover",
  webtoon: "Webtoon",
};

/** Human label for a tag slug, e.g. "non_canon" -> "Non-canon". */
export function tagLabel(tag: string): string {
  return TAGS[tag] ?? tag.replace(/_/g, " ");
}
