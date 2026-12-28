import { error } from "@sveltejs/kit";
import meta from "$lib/meta.json";
import { LIBRARY } from "$lib/books";
import type { EntryGenerator, PageServerLoad } from "./$types";

export const prerender = true;

type Row = { slug: number | string; title: string; category: string };
const books = meta as unknown as Record<string, Record<string, Row[]>>;

export const entries: EntryGenerator = () =>
  Object.keys(books).map((book) => ({ book }));

export const load: PageServerLoad = ({ params }) => {
  const lib = LIBRARY[params.book];
  if (!lib || !books[params.book]) error(404, "Book not found");
  // Only the default translation's chapters are sent with the page. Other
  // translations load on demand from their own toc-<book>-<tl>.json file.
  const defaultTL = lib.defaultTl;
  const chapters = books[params.book][defaultTL].map(({ slug, title, category }) => ({
    slug,
    title,
    category,
  }));
  return { tls: Object.values(lib.tls), defaultTL, chapters };
};
