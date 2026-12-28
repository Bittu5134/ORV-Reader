// Derives every reading "variant" (auto / a specific TL / auto for another language)
// from books.json (written by scripts/build_web.py), plus the flat list of reader pages.
//
// URL scheme (old chapter URLs keep working):
//   /stories/{book}/read/ch_{n}               auto, default language   (legacy URL)
//   /stories/{book}/read/{tl}/ch_{n}          one specific translation
//   /stories/{book}/read/auto-{lang}/ch_{n}   auto, another language
//   /stories/{book}/  /stories/{book}/{tl}/  /stories/{book}/auto-{lang}/   chapter lists
import fs from "node:fs";

const BOOKS_JSON = new URL("./books.json", import.meta.url);

function load() {
  if (!fs.existsSync(BOOKS_JSON)) {
    throw new Error("website/src/_data/books.json missing: run `python3 scripts/build_web.py` first");
  }
  return JSON.parse(fs.readFileSync(BOOKS_JSON, "utf8"));
}

const chUrl = (base, slug) => `${base}ch_${slug}`;

export default function () {
  const data = load();
  const books = [];
  const pages = [];
  const tocs = [];

  for (const bookId of data.order) {
    const b = data.books[bookId];
    const sectionTitle = Object.fromEntries((b.sections || []).map((s) => [s.id, s.title]));
    const tlList = Object.values(b.tls).sort((x, y) => x.priority - y.priority || x.id.localeCompare(y.id));
    const langs = [...new Set(tlList.map((t) => t.lang))];
    const root = `/stories/${bookId}/`;

    // ---- variants ----
    const variants = [];
    for (const lang of [b.defaultLang, ...langs.filter((l) => l !== b.defaultLang)]) {
      if (!b.auto[lang]) continue;
      const isDefault = lang === b.defaultLang;
      const id = isDefault ? "auto" : `auto-${lang}`;
      const langName = tlList.find((t) => t.lang === lang)?.langName || lang;
      variants.push({
        id,
        kind: "auto",
        lang,
        label: isDefault ? "Auto" : `Auto (${langName})`,
        description: "Picks the best available translation for every chapter.",
        listUrl: isDefault ? root : `${root}${id}/`,
        base: isDefault ? `${root}read/` : `${root}read/${id}/`,
        entries: b.chapters.map((ch) => ({ ch, tl: b.auto[lang][ch.slug].tl, fallback: b.auto[lang][ch.slug].fallback })),
      });
    }
    for (const t of tlList) {
      variants.push({
        id: t.id,
        kind: "tl",
        lang: t.lang,
        label: t.name,
        description: t.description,
        tl: t,
        listUrl: `${root}${t.id}/`,
        base: `${root}read/${t.id}/`,
        entries: b.chapters.filter((ch) => ch.tls[t.id]).map((ch) => ({ ch, tl: t.id, fallback: false })),
      });
    }
    const autoDefault = variants[0];

    // ---- sections for chapter lists ----
    for (const v of variants) {
      const groups = [];
      for (const e of v.entries) {
        const sid = e.ch.section || "other";
        let g = groups.at(-1);
        if (!g || g.id !== sid) groups.push((g = { id: sid, title: sectionTitle[sid] || sid, items: [] }));
        g.items.push({
          slug: e.ch.slug,
          title: e.ch.tls[e.tl].title,
          category: e.ch.category,
          url: chUrl(v.base, e.ch.slug),
          tl: e.tl,
          fallback: e.fallback,
        });
      }
      v.groups = groups;
      v.count = v.entries.length;
      tocs.push({
        url: `${v.base}toc.json`,
        items: v.entries.map((e) => [e.ch.slug, e.ch.tls[e.tl].title, sectionTitle[e.ch.section] || ""]),
      });
    }

    const book = {
      ...b,
      id: bookId,
      root,
      tlList,
      variants,
      // compact list for the reader's contents dialog (translation switcher)
      variantLinks: variants.map((v) => ({ id: v.id, label: v.label, toc: `${v.base}toc.json`, base: v.base })),
      chapterCount: b.chapters.length,
      firstUrl: b.chapters.length ? chUrl(autoDefault.base, b.chapters[0].slug) : root,
      words: b.chapters.reduce((s, ch) => s + Math.max(...Object.values(ch.tls).map((x) => x.words)), 0),
    };
    delete book.chapters;
    delete book.auto;
    books.push(book);

    // ---- reader pages ----
    for (const v of variants) {
      v.entries.forEach((e, i) => {
        const ch = e.ch;
        const tlInfo = b.tls[e.tl];
        const url = chUrl(v.base, ch.slug);
        const prevE = v.entries[i - 1];
        const nextE = v.entries[i + 1];
        const link = (x) => (x ? { url: chUrl(v.base, x.ch.slug), title: x.ch.tls[x.tl].title, slug: x.ch.slug } : null);

        // TL page that auto picks for the default language points its canonical at the
        // (legacy, already indexed) auto URL; everything else is its own canonical.
        const autoPick = b.auto[b.defaultLang]?.[ch.slug];
        const canonical =
          v.kind === "tl" && autoPick && autoPick.tl === v.id && !autoPick.fallback ? chUrl(autoDefault.base, ch.slug) : url;

        // Gap notice: a TL that skips chapters says where the missing ones can be read
        let gap = null;
        if (v.kind === "tl" && nextE && nextE.ch.n !== ch.n + 1) {
          const missing = b.chapters[ch.n + 1];
          gap = { from: missing.slug, to: b.chapters[nextE.ch.n - 1].slug, url: chUrl(autoDefault.base, missing.slug) };
        }

        pages.push({
          bookId,
          bookTitle: b.title,
          bookShort: b.shortTitle,
          bookRoot: root,
          variant: { id: v.id, kind: v.kind, label: v.label, listUrl: v.listUrl, tocUrl: `${v.base}toc.json` },
          slug: ch.slug,
          url,
          canonical,
          tl: e.tl,
          tlName: tlInfo.name,
          lang: tlInfo.lang,
          fallback: e.fallback,
          title: ch.tls[e.tl].title,
          category: ch.category,
          section: sectionTitle[ch.section] || "",
          words: ch.tls[e.tl].words,
          discussion: ch.discussion,
          sourcePath: ch.tls[e.tl].path,
          fragment: `${bookId}/${e.tl}/${ch.slug}.html`,
          position: i + 1,
          total: v.entries.length,
          prev: link(prevE),
          next: link(nextE),
          gap,
          choices: [
            ...variants
              .filter((o) => o.kind === "auto")
              .map((o) => ({ id: o.id, label: o.label, url: chUrl(o.base, ch.slug), active: o.id === v.id, auto: true })),
            ...tlList
              .filter((t) => ch.tls[t.id])
              .map((t) => ({ id: t.id, label: t.name, url: chUrl(`${root}read/${t.id}/`, ch.slug), active: t.id === v.id })),
          ],
          available: Object.keys(ch.tls),
        });
      });
    }
    for (const v of variants) delete v.entries; // templates only need `groups`
  }

  const listPages = books.flatMap((book) => book.variants.map((variant) => ({ book, variant })));
  return { books, pages, tocs, listPages, bookById: Object.fromEntries(books.map((b) => [b.id, b])) };
}
