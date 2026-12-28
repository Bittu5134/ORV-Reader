import meta from "$lib/meta.json";
import { SITE_ORIGIN } from "$lib/site";
import type { RequestHandler } from "./$types";

// Prerendered to build/sitemap.xml. Lists every public page: the static pages,
// each book, and every chapter of every translation.
export const prerender = true;

const books = meta as unknown as Record<
  string,
  Record<string, { slug: number }[]>
>;

export const GET: RequestHandler = () => {
  const paths = ["/", "/book/", "/gallery/", "/download/", "/donate/"];
  for (const book of Object.keys(books)) paths.push(`/book/${book}/`);
  for (const [book, tls] of Object.entries(books)) {
    for (const [tl, chapters] of Object.entries(tls)) {
      for (const ch of chapters) paths.push(`/read/${book}/${tl}/${ch.slug}/`);
    }
  }

  const urls = paths
    .map((p) => `  <url><loc>${SITE_ORIGIN}${p}</loc></url>`)
    .join("\n");
  const body = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`;

  return new Response(body, {
    headers: { "Content-Type": "application/xml; charset=utf-8" },
  });
};
