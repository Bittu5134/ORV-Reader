// Books on the site. Chapter lists and translations come from the build
// (meta.json, library.json, written by scripts/build_web.py); this holds what
// the build does not know: titles, synopses and cover art.
import library from "$lib/library.json";
import coverOrv from "$lib/assets/covers/orv.webp?enhanced";
import coverCont from "$lib/assets/covers/cont.webp?enhanced";
import coverSide from "$lib/assets/covers/side.webp?enhanced";

export type TlInfo = {
  id: string;
  label: string;
  translator: string;
  description: string;
  default: boolean;
  chapters: number;
  first: string | null;
  last: string | null;
  epub: string;
  words: number;
};

export type LibraryBook = { tls: Record<string, TlInfo>; defaultTl: string };
export const LIBRARY = library as unknown as Record<string, LibraryBook>;

export const BOOKS = {
  orv: {
    id: "orv",
    title: "Omniscient Reader's Viewpoint",
    shortTitle: "ORV",
    cardLabel: "ORV",
    author: "Sing Shong",
    status: "Completed",
    cover: coverOrv,
    synopsis:
      'Dokja, an average office worker, finds his favorite web novel "Three Ways to Survive the Apocalypse" becoming reality. With unique knowledge of the impending doom, he strives to alter the story\'s fate and reshape his world.',
  },
  cont: {
    id: "cont",
    title: "Omniscient Reader's Viewpoint: Sequel",
    shortTitle: "ORV Sequel",
    cardLabel: "ORV Sequel (CH 553+)",
    author: "Sing Shong",
    status: "Ongoing",
    cover: coverCont,
    synopsis:
      'The story follows Lee Hakhyun, the author of ORV from another worldline. He transmigrates into "Ways of Survival" with other ORV readers. However, the scenarios have been messed up due to the participation of ORV readers and KimCom.',
  },
  side: {
    id: "side",
    title: "One Shot Stories",
    shortTitle: "One Shots",
    cardLabel: "One Shot Stories",
    author: "Sing Shong",
    status: "Completed",
    cover: coverSide,
    synopsis:
      "Collection of short stories released after the completion of the main novel, and can be read anytime after completing the main story.",
  },
} as const;

export type BookId = keyof typeof BOOKS;
export const BOOK_IDS = Object.keys(BOOKS) as BookId[];

export function bookTitle(id: string): string {
  return (BOOKS as Record<string, { title: string }>)[id]?.title ?? id.toUpperCase();
}

export const REPO = "https://github.com/Bittu5134/ORV-Reader";
export const DISCORD = "https://discord.gg/CZdNvKaNNr";
export const RELEASES = `${REPO}/releases/latest/download`;
