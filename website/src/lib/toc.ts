// Chapter lists per book and translation. scripts/build_web.py writes one small
// JSON per pair to src/lib/generated/toc-<book>-<tl>.json. Each is hashed and
// fetched only when needed, then cached for the rest of the session.
export type TocEntry = { slug: string; title: string; category: string };

const tocUrls = import.meta.glob("./generated/toc-*.json", {
  query: "?url",
  import: "default",
}) as Record<string, () => Promise<string>>;

const tocCache = new Map<string, Promise<TocEntry[]>>();

export function loadToc(book: string, tl: string): Promise<TocEntry[]> {
  const key = `${book}-${tl}`;
  let p = tocCache.get(key);
  if (!p) {
    const loader = tocUrls[`./generated/toc-${key}.json`];
    p = loader
      ? loader()
          .then((url) =>
            fetch(url).then((r) => r.json() as Promise<TocEntry[]>),
          )
          .catch(() => {
            tocCache.delete(key);
            return [];
          })
      : Promise.resolve([]);
    tocCache.set(key, p);
  }
  return p;
}
