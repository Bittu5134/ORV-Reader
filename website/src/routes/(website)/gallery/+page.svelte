<script lang="ts">
  import { onMount } from "svelte";
  import { afterNavigate, replaceState } from "$app/navigation";
  import Icon from "$lib/icons/Icon.svelte";
  import Lightbox from "$lib/gallery/Lightbox.svelte";
  import FacetGroup, { type FacetOption } from "$lib/gallery/FacetGroup.svelte";
  import { clampRatio, justifyRows } from "$lib/gallery/justify";
  import {
    activeValues,
    addClauses,
    applyClauses,
    clauseText,
    clearField,
    facetCounts,
    pageNumbers,
    pageWindow,
    parseLegacyHash,
    parseQuery,
    serializeQuery,
    sortEntries,
    volDisplay,
    volIdToKey,
    volKey,
    SORT_MODES,
    type Clause,
    type Entry,
    type Field,
    type SortMode,
  } from "$lib/gallery/query";
  import {
    CATEGORY_LIST,
    CATEGORY_MAP,
    KIND_LIST,
    KIND_MAP,
    tagLabel,
    type ArtKind,
    type GalleryBookId,
    type GalleryCategory,
    type GalleryData,
    type GalleryItem,
  } from "$lib/gallery/types";
  import type { PageData } from "./$types";

  let { data }: { data: PageData } = $props();
  const galleryData = $derived(data.galleryData as GalleryData);

  // Books with illustrations (the one-shots have none yet)
  const BOOK_IDS = $derived(
    (["orv", "cont", "side"] as GalleryBookId[]).filter((id) => galleryData.books[id]),
  );
  const ALL_UNLOCKED = 99;
  const PAGE_SIZE = 48;
  const SORT_LABELS: Record<SortMode, string> = {
    volume: "Story order",
    artist: "Artist A–Z",
    random: "Shuffle",
  };
  const FIELD_LABELS: Record<Field, string> = {
    kind: "Source",
    vol: "Part",
    cat: "Type",
    char: "Character",
    artist: "Artist",
    tag: "Style",
    word: "Text",
  };

  // --- State ---
  // The query string is the only filter state. Facets, chips and the search box all read and write it.
  let bookId = $state<GalleryBookId>("orv");
  let query = $state("");
  let draft = $state("");
  let sortMode = $state<SortMode>("volume");
  // Rows: whole images in justified rows that fill the width (Flickr, Google Photos).
  // Grid: even cropped tiles (wallhaven, boorus).
  let viewMode = $state<"rows" | "grid">("rows");
  let rowsWidth = $state(0);
  const ROW_GAP = 10;
  let shuffleSeed = $state(1);
  let page = $state(1);
  let ready = $state(false);
  let showFilters = $state(false);
  let searchFocused = $state(false);
  let highlighted = $state(-1);
  let searchInput = $state<HTMLInputElement | null>(null);
  let resultsTop = $state<HTMLElement | null>(null);

  // Spoiler guard
  let safeVolumeLimit = $state(1);
  let readerChapter = $state(0);
  let detectedFromHistory = $state(false);
  let revealed = $state<Record<string, boolean>>({});

  let lightboxIndex = $state<number | null>(null);

  // --- Derived ---
  const book = $derived(galleryData.books[bookId] ?? galleryData.books.orv!);

  const entries = $derived.by<Entry[]>(() =>
    book.volumes.flatMap((vol) =>
      vol.items.map((item) => ({
        ...item,
        volId: vol.id,
        volNumber: vol.number,
        volLabel: vol.label,
        volRoman: vol.roman,
      })),
    ),
  );

  const clauses = $derived(parseQuery(query));

  // What is being typed filters live; Enter or Space turns it into a chip.
  const liveClauses = $derived.by<Clause[]>(() => {
    const typed = parseQuery(draft).filter(
      (c) => !(c.field === "word" && c.value.endsWith(":")),
    );
    return typed.length ? addClauses(clauses, typed) : clauses;
  });

  const matched = $derived(applyClauses(entries, liveClauses));
  const ordered = $derived(sortEntries(matched, sortMode, shuffleSeed));
  const win = $derived(pageWindow(ordered.length, page, PAGE_SIZE));
  const pageItems = $derived(ordered.slice(win.start, win.end));
  const pageList = $derived(pageNumbers(win.current, win.pages));
  const rowTarget = $derived(rowsWidth < 640 ? 150 : rowsWidth < 1024 ? 200 : 240);
  const rows = $derived(
    viewMode === "rows" && rowsWidth > 0
      ? justifyRows(
          pageItems.map((e) => clampRatio(e.width, e.height)),
          rowsWidth,
          rowTarget,
          ROW_GAP,
        )
      : [],
  );
  const hiddenCount = $derived(
    safeVolumeLimit >= ALL_UNLOCKED ? 0 : matched.filter(isItemBlurred).length,
  );
  const filterCount = $derived(clauses.filter((c) => c.field !== "word").length);

  // Totals across the whole book, for search suggestions
  const totals = $derived.by(() => {
    const kind = new Map<string, number>();
    const cat = new Map<string, number>();
    const vol = new Map<string, number>();
    const tag = new Map<string, number>();
    const char = new Map<string, number>();
    const artist = new Map<string, number>();
    const bump = (m: Map<string, number>, k: string) =>
      k && m.set(k, (m.get(k) ?? 0) + 1);
    for (const e of entries) {
      bump(kind, e.kind);
      bump(cat, e.category);
      bump(vol, volKey(e));
      bump(artist, e.artist);
      for (const t of e.tags) bump(tag, t);
      for (const c of e.characters) bump(char, c);
    }
    return { kind, cat, vol, tag, char, artist };
  });

  const hasArtists = $derived(totals.artist.size > 0);

  // --- Facets: each count assumes every other filter stays as it is ---
  function allCount(field: Field): number {
    return applyClauses(entries, liveClauses, field).length;
  }

  function byCount(a: FacetOption, b: FacetOption): number {
    return b.count - a.count || a.label.localeCompare(b.label);
  }

  const kindOptions = $derived.by<FacetOption[]>(() => {
    const counts = facetCounts(entries, liveClauses, "kind", (e) => [e.kind]);
    return KIND_LIST.map((k) => ({
      value: k.id,
      label: k.label,
      count: counts.get(k.id) ?? 0,
    }));
  });

  const volOptions = $derived.by<FacetOption[]>(() => {
    const counts = facetCounts(entries, liveClauses, "vol", (e) => [volKey(e)]);
    return book.volumes.map((v) => {
      const key = volIdToKey(v.id);
      const locked = safeVolumeLimit < ALL_UNLOCKED && v.number > safeVolumeLimit;
      return {
        value: key,
        // Volume titles past the spoiler limit stay hidden
        label:
          v.id === "bonus"
            ? "Side stories"
            : locked
              ? v.label
              : `${v.label} · ${v.title}`,
        count: counts.get(key) ?? 0,
        locked,
      };
    });
  });

  const catOptions = $derived.by<FacetOption[]>(() => {
    const counts = facetCounts(entries, liveClauses, "cat", (e) => [e.category]);
    return CATEGORY_LIST.map((c) => ({
      value: c.id,
      label: c.label,
      icon: c.icon,
      count: counts.get(c.id) ?? 0,
    }));
  });

  const artistOptions = $derived.by<FacetOption[]>(() => {
    const counts = facetCounts(entries, liveClauses, "artist", (e) => [e.artist]);
    return [...counts.entries()]
      .map(([name, count]) => ({ value: name, label: name, count }))
      .sort(byCount);
  });

  const charName = (slug: string) => book.characters[slug] ?? tagLabel(slug);

  const charOptions = $derived.by<FacetOption[]>(() => {
    const counts = facetCounts(entries, liveClauses, "char", (e) => e.characters);
    const pinned = clauses.filter((c) => c.field === "char").map((c) => c.value);
    for (const t of pinned) if (!counts.has(t)) counts.set(t, 0);
    return [...counts.entries()]
      .map(([slug, count]) => ({ value: slug, label: charName(slug), count }))
      .sort(byCount);
  });

  const tagOptions = $derived.by<FacetOption[]>(() => {
    const counts = facetCounts(entries, liveClauses, "tag", (e) => e.tags);
    const pinned = clauses.filter((c) => c.field === "tag").map((c) => c.value);
    for (const t of pinned) if (!counts.has(t)) counts.set(t, 0);
    return [...counts.entries()]
      .map(([tag, count]) => ({ value: tag, label: tagLabel(tag), count }))
      .sort(byCount);
  });

  // Artist values may be typed in any case; match them to the facet's spelling
  const artistActive = $derived(
    activeValues(clauses, "artist").map(
      (v) =>
        artistOptions.find((o) => o.value.toLowerCase() === v.toLowerCase())
          ?.value ?? v,
    ),
  );

  // --- Search suggestions ---
  interface Suggestion {
    clause: Clause;
    label: string;
    hint: string;
    count: number;
  }

  const suggestions = $derived.by<Suggestion[]>(() => {
    let text = draft.trim().toLowerCase();
    if (!text) return [];
    const neg = text.startsWith("-");
    if (neg) text = text.slice(1);
    text = text.replace(/"/g, "");
    const colon = text.indexOf(":");
    const field = colon > 0 ? text.slice(0, colon) : "";
    const needle = (colon > 0 ? text.slice(colon + 1) : text)
      .replace(/_/g, " ")
      .trim();
    const wants = (f: Field) => !field || field === f;
    const hit = (...values: string[]) =>
      !needle || values.some((s) => s.toLowerCase().includes(needle));

    const out: Suggestion[] = [];
    const push = (f: Field, value: string, label: string, count: number) => {
      if (count > 0) {
        out.push({ clause: { field: f, value, neg }, label, hint: FIELD_LABELS[f], count });
      }
    };

    if (wants("kind")) {
      for (const k of KIND_LIST) {
        if (hit(k.id, k.label)) push("kind", k.id, k.label, totals.kind.get(k.id) ?? 0);
      }
    }
    if (wants("cat")) {
      for (const c of CATEGORY_LIST) {
        if (hit(c.id, c.label)) push("cat", c.id, c.label, totals.cat.get(c.id) ?? 0);
      }
    }
    if (wants("vol")) {
      for (const v of book.volumes) {
        const key = volIdToKey(v.id);
        if (hit(key, v.label)) push("vol", key, v.label, totals.vol.get(key) ?? 0);
      }
    }
    if (wants("artist")) {
      for (const [name, n] of totals.artist) if (hit(name)) push("artist", name, name, n);
    }
    if (wants("char")) {
      for (const [slug, n] of totals.char) {
        if (hit(slug, charName(slug))) push("char", slug, charName(slug), n);
      }
    }
    if (wants("tag")) {
      for (const [tag, n] of totals.tag) if (hit(tagLabel(tag))) push("tag", tag, tagLabel(tag), n);
    }

    const starts = (s: Suggestion) =>
      needle && s.label.toLowerCase().startsWith(needle) ? 1 : 0;
    return out.sort((a, b) => starts(b) - starts(a) || b.count - a.count).slice(0, 8);
  });

  const suggestOpen = $derived(searchFocused && suggestions.length > 0);

  // --- Query edits ---
  function setClauses(next: Clause[]) {
    query = serializeQuery(next);
    page = 1;
    lightboxIndex = null;
  }

  function toggleFacet(field: Field, value: string) {
    const same = (c: Clause) =>
      c.field === field && !c.neg && c.value.toLowerCase() === value.toLowerCase();
    setClauses(
      clauses.some(same)
        ? clauses.filter((c) => !same(c))
        : addClauses(clauses, [{ field, value, neg: false }]),
    );
  }

  function toggleExclude(field: Field, value: string) {
    const same = (c: Clause) => c.field === field && c.value === value;
    const isOff = clauses.some((c) => same(c) && c.neg);
    setClauses(
      isOff
        ? clauses.filter((c) => !(same(c) && c.neg))
        : [...clauses.filter((c) => !same(c)), { field, value, neg: true }],
    );
  }

  function addFilter(field: Field, value: string) {
    setClauses(addClauses(clauses, [{ field, value, neg: false }]));
  }

  function removeClause(index: number) {
    setClauses(clauses.filter((_, i) => i !== index));
  }

  function clearAll() {
    draft = "";
    setClauses([]);
  }

  function commitDraft() {
    const incoming = parseQuery(draft);
    draft = "";
    highlighted = -1;
    if (incoming.length) setClauses(addClauses(clauses, incoming));
  }

  function applySuggestion(s: Suggestion) {
    draft = "";
    highlighted = -1;
    setClauses(addClauses(clauses, [s.clause]));
    searchInput?.focus();
  }

  function quotesBalanced(s: string): boolean {
    return (s.match(/"/g)?.length ?? 0) % 2 === 0;
  }

  function onSearchKey(e: KeyboardEvent) {
    if (e.key === "ArrowDown" && suggestOpen) {
      e.preventDefault();
      highlighted = Math.min(suggestions.length - 1, highlighted + 1);
    } else if (e.key === "ArrowUp" && suggestOpen) {
      e.preventDefault();
      highlighted = Math.max(-1, highlighted - 1);
    } else if (e.key === "Enter") {
      e.preventDefault();
      const pick = suggestOpen ? suggestions[highlighted] : undefined;
      if (pick) applySuggestion(pick);
      else commitDraft();
    } else if (e.key === " " && draft.trim() && quotesBalanced(draft)) {
      e.preventDefault();
      commitDraft();
    } else if (e.key === "Backspace" && draft === "" && clauses.length > 0) {
      // Pull the last chip back into the box so it can be edited
      e.preventDefault();
      const last = clauses[clauses.length - 1];
      setClauses(clauses.slice(0, -1));
      draft = clauseText(last);
    } else if (e.key === "Escape") {
      draft = "";
      highlighted = -1;
      searchInput?.blur();
    }
  }

  function chipLabel(c: Clause): string {
    switch (c.field) {
      case "kind":
        return KIND_MAP[c.value as ArtKind]?.label ?? c.value;
      case "cat":
        return CATEGORY_MAP[c.value as GalleryCategory]?.label ?? c.value;
      case "vol":
        return c.value === "extra" ? "Side stories" : c.value.toUpperCase();
      case "tag":
        return tagLabel(c.value);
      case "char":
        return charName(c.value);
      default:
        return c.value;
    }
  }

  function goPage(p: number) {
    page = p;
    resultsTop?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // --- Spoiler guard ---
  function isItemBlurred(item: GalleryItem): boolean {
    if (revealed[item.id] || safeVolumeLimit >= ALL_UNLOCKED) return false;
    const entry = item as Entry;
    if (entry.volNumber !== undefined && entry.volNumber > safeVolumeLimit) return true;
    if (item.spoiler) return true;
    // Misc art tied to a chapter stays hidden until the reader gets there
    return Boolean(item.misc && item.chapterSlug > readerChapter);
  }

  function spoilerStorageKey(id: GalleryBookId): string {
    return `${id}GallerySpoilerLimit`;
  }

  function readReaderChapter(id: GalleryBookId): number {
    try {
      const parsed = JSON.parse(localStorage.getItem("lastRead") ?? "null");
      if (parsed?.book === id) {
        const ch = Number.parseInt(String(parsed.slug), 10);
        return Number.isNaN(ch) ? 0 : ch;
      }
    } catch {
      // Ignore malformed history
    }
    return 0;
  }

  function loadSpoilerLimit(id: GalleryBookId) {
    detectedFromHistory = false;
    readerChapter = readReaderChapter(id);
    const saved = Number.parseInt(localStorage.getItem(spoilerStorageKey(id)) ?? "", 10);
    if (!Number.isNaN(saved)) {
      safeVolumeLimit = saved;
      return;
    }
    // Nothing read yet: only the first part of the book is shown unblurred
    safeVolumeLimit = galleryData.books[id]?.volumes[0]?.number ?? 1;
    if (readerChapter > 0) {
      for (const v of galleryData.books[id]?.volumes ?? []) {
        const [lo, hi] = v.chapterRange;
        if (lo && hi && readerChapter >= lo && readerChapter <= hi) {
          safeVolumeLimit = v.number;
          detectedFromHistory = true;
          break;
        }
      }
    }
  }

  function setSpoilerLimit(value: number) {
    safeVolumeLimit = value;
    detectedFromHistory = false;
    localStorage.setItem(spoilerStorageKey(bookId), String(value));
  }

  function setBook(id: GalleryBookId) {
    bookId = id;
    page = 1;
    lightboxIndex = null;
    loadSpoilerLimit(id);
  }

  function openCard(item: Entry, index: number) {
    if (isItemBlurred(item)) {
      revealed = { ...revealed, [item.id]: true };
      return;
    }
    lightboxIndex = index;
  }

  /** Short links such as /gallery#part3 or #cont-part7 become ?book=cont&q=vol:7. */
  function applyLegacyHash() {
    const legacy = parseLegacyHash(window.location.hash);
    if (!legacy) return;
    if (legacy.book !== bookId) setBook(legacy.book);
    if (legacy.vol) addFilter("vol", legacy.vol);
  }

  // Keep the URL shareable: ?book=cont&q=kind:fan+vol:7&sort=artist&page=2
  $effect(() => {
    if (!ready) return;
    const params = new URLSearchParams();
    if (bookId !== "orv") params.set("book", bookId);
    if (query) params.set("q", query);
    if (sortMode !== "volume") params.set("sort", sortMode);
    if (viewMode !== "rows") params.set("view", viewMode);
    if (win.current > 1) params.set("page", String(win.current));
    const qs = params.toString();
    const next = `${window.location.pathname}${qs ? `?${qs}` : ""}`;
    const now = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    if (next !== now) replaceState(next, {});
  });

  // replaceState throws until the router has started, which is after mount;
  // the first afterNavigate is the earliest safe point to sync the URL.
  afterNavigate(() => {
    ready = true;
  });

  onMount(() => {
    const params = new URLSearchParams(window.location.search);
    const b = params.get("book");
    if ((b === "orv" || b === "cont" || b === "side") && galleryData.books[b]) bookId = b;
    query = serializeQuery(parseQuery(params.get("q") ?? ""));
    const s = params.get("sort");
    if (s && (SORT_MODES as readonly string[]).includes(s)) sortMode = s as SortMode;
    if (params.get("view") === "grid") viewMode = "grid";
    const p = Number.parseInt(params.get("page") ?? "", 10);
    if (p > 1) page = p;

    loadSpoilerLimit(bookId);
    applyLegacyHash();

    // "/" focuses search, as on most image boards
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "/" || lightboxIndex !== null) return;
      const t = e.target as HTMLElement | null;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
      e.preventDefault();
      searchInput?.focus();
    };

    window.addEventListener("hashchange", applyLegacyHash);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("hashchange", applyLegacyHash);
      window.removeEventListener("keydown", onKey);
    };
  });
</script>

<svelte:head>
  <title>Gallery — {book.title} | ORV-Reader</title>
  <meta
    name="description"
    content="Search official and fan art for Omniscient Reader's Viewpoint and its sequel by source, part, type, character, artist and tag."
  />
</svelte:head>

<main class="min-h-dvh pb-20">
  <div class="mx-auto max-w-[96rem] px-4 sm:px-6 lg:px-8 pt-16 sm:pt-20">
    <!-- Header: what this is, which book, how much to spoil -->
    <header
      class="flex flex-col gap-4 md:flex-row md:items-end md:justify-between pb-5"
    >
      <div>
        <p class="text-xs font-mono uppercase tracking-[0.2em] text-primary/90">
          Gallery
        </p>
        <h1 class="mt-1 text-3xl sm:text-4xl font-bold tracking-tight">
          Visual Archive
        </h1>
        <p class="mt-1.5 max-w-xl text-sm text-base-content/80">
          {entries.length} official and fan works for {book.title}. Search, or
          narrow down with the filters.
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div
          class="inline-flex h-9 items-center gap-1 rounded-lg border border-white/10 bg-base-200/70 p-1"
          role="radiogroup"
          aria-label="Book"
        >
          {#each BOOK_IDS as id (id)}
            {@const on = bookId === id}
            <button
              type="button"
              role="radio"
              aria-checked={on}
              onclick={() => setBook(id)}
              class="h-7 rounded-md px-3 text-xs font-bold transition-colors cursor-pointer {on
                ? 'bg-primary text-primary-content'
                : 'text-base-content/85 hover:bg-white/5'}"
            >
              {galleryData.books[id]?.shortTitle}
            </button>
          {/each}
        </div>

        <label
          class="flex h-9 items-center gap-2 rounded-lg border border-white/10 bg-base-200/70 pl-3 pr-1"
          title={detectedFromHistory
            ? "Set from your reading progress"
            : "Art past this point stays hidden until you click it"}
        >
          <Icon
            icon="material-symbols:shield-outline-rounded"
            class="size-4 text-primary/80"
          />
          <span
            class="text-[11px] font-mono uppercase tracking-wider text-base-content/75"
          >
            Spoilers
          </span>
          <select
            class="select select-ghost select-sm h-8 min-h-8 w-auto pl-1 text-xs font-medium"
            value={safeVolumeLimit}
            onchange={(e) => setSpoilerLimit(Number(e.currentTarget.value))}
          >
            {#each book.volumes as v (v.id)}
              <option value={v.number}>
                {`Up to ${v.label}`}
              </option>
            {/each}
            <option value={ALL_UNLOCKED}>Show everything</option>
          </select>
        </label>
      </div>
    </header>

    <!-- Search: typed text and every active filter, as chips -->
    <div class="relative">
      <div
        class="flex min-h-12 flex-wrap items-center gap-1.5 rounded-xl border bg-base-200/80 px-3 py-2 backdrop-blur-md transition-colors {searchFocused
          ? 'border-primary/60'
          : 'border-white/12'}"
        onclick={() => searchInput?.focus()}
        role="presentation"
      >
        <Icon
          icon="material-symbols:search-rounded"
          class="size-5 shrink-0 text-base-content/75"
        />
        {#each clauses as c, i (`${clauseText(c)}-${i}`)}
          <span
            class="inline-flex max-w-full items-center gap-1 rounded-md py-0.5 pl-2 pr-0.5 text-xs {c.neg
              ? 'bg-error/15 text-error'
              : 'bg-primary/15 text-primary'}"
          >
            {#if c.field !== "word"}
              <span class="font-mono text-[11px] uppercase tracking-wider opacity-85">
                {c.neg ? "not " : ""}{FIELD_LABELS[c.field]}
              </span>
            {:else if c.neg}
              <span class="font-mono text-[11px] uppercase tracking-wider opacity-85">not</span>
            {/if}
            <span class="truncate font-semibold">{chipLabel(c)}</span>
            <button
              type="button"
              class="inline-flex size-5 items-center justify-center rounded hover:bg-black/20 cursor-pointer"
              aria-label="Remove {FIELD_LABELS[c.field]} {chipLabel(c)}"
              onclick={(e) => {
                e.stopPropagation();
                removeClause(i);
              }}
            >
              <Icon icon="material-symbols:close-rounded" class="size-3.5" />
            </button>
          </span>
        {/each}
        <input
          bind:this={searchInput}
          bind:value={draft}
          oninput={() => {
            highlighted = -1;
            page = 1;
          }}
          onkeydown={onSearchKey}
          onfocus={() => (searchFocused = true)}
          onblur={() => (searchFocused = false)}
          type="text"
          role="combobox"
          aria-label="Search artwork"
          aria-expanded={suggestOpen}
          aria-controls="gallery-suggestions"
          aria-autocomplete="list"
          aria-activedescendant={highlighted >= 0 ? `suggestion-${highlighted}` : undefined}
          autocomplete="off"
          spellcheck="false"
          placeholder={clauses.length ? "Add more…" : "Search art, tags, artists…"}
          class="min-w-40 flex-1 bg-transparent py-1 text-sm outline-none placeholder:text-base-content/70"
        />
        {#if query || draft}
          <button
            type="button"
            class="btn btn-ghost btn-xs h-7 rounded-md px-2 text-xs"
            onclick={(e) => {
              e.stopPropagation();
              clearAll();
            }}
          >
            Clear
          </button>
        {:else}
          <kbd class="kbd kbd-xs hidden sm:inline-flex" title="Press / to search">/</kbd>
        {/if}
      </div>

      {#if suggestOpen}
        <ul
          id="gallery-suggestions"
          role="listbox"
          aria-label="Suggestions"
          class="absolute inset-x-0 top-full z-30 mt-1.5 overflow-hidden rounded-xl border border-white/12 bg-base-200/95 py-1 shadow-2xl backdrop-blur-md"
        >
          {#each suggestions as s, i (`${s.clause.field}:${s.clause.value}`)}
            <li id="suggestion-{i}" role="option" aria-selected={i === highlighted}>
              <button
                type="button"
                tabindex="-1"
                onmousedown={(e) => {
                  e.preventDefault();
                  applySuggestion(s);
                }}
                onmouseenter={() => (highlighted = i)}
                class="flex w-full items-center justify-between gap-3 px-3 py-1.5 text-left text-sm cursor-pointer {i ===
                highlighted
                  ? 'bg-primary/15 text-primary'
                  : 'text-base-content/80'}"
              >
                <span class="flex min-w-0 items-center gap-2">
                  <span
                    class="w-16 shrink-0 font-mono text-[11px] uppercase tracking-wider opacity-75"
                  >
                    {s.clause.neg ? "not " : ""}{s.hint}
                  </span>
                  <span class="truncate">{s.label}</span>
                </span>
                <span class="font-mono text-xs tabular-nums opacity-75">{s.count}</span>
              </button>
            </li>
          {/each}
          <li
            class="border-t border-white/10 px-3 pb-1 pt-1.5 text-xs text-base-content/70"
            role="presentation"
          >
            ↑↓ to pick · Enter to add · or Enter with nothing picked to search
            for “{draft.trim()}”
          </li>
        </ul>
      {/if}
    </div>

    <p class="mt-2 px-1 text-xs leading-relaxed text-base-content/70">
      Filters can be typed too:
      <code class="text-base-content/80">kind:fan</code>
      <code class="text-base-content/80">vol:3</code>
      <code class="text-base-content/80">char:kim_dokja</code>
      <code class="text-base-content/80">tag:non_canon</code>
      <code class="text-base-content/80">artist:"name"</code>. Put
      <code class="text-base-content/80">-</code> in front to exclude.
    </p>

    <div class="mt-6 grid gap-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
      <!-- Facets: the only place to browse by field -->
      <aside class="{showFilters ? 'block' : 'hidden'} lg:block" aria-label="Filters">
        <div
          class="space-y-5 rounded-xl border border-white/10 bg-base-200/80 p-2.5 backdrop-blur-md lg:sticky lg:top-6 lg:max-h-[calc(100dvh-3rem)] lg:overflow-y-auto custom-scrollbar"
        >
          <FacetGroup
            title="Source"
            options={kindOptions}
            active={activeValues(clauses, "kind")}
            allLabel="All sources"
            allCount={allCount("kind")}
            onToggle={(v) => toggleFacet("kind", v)}
            onClear={() => setClauses(clearField(clauses, "kind"))}
          />
          <FacetGroup
            title="Tags"
            multi
            options={tagOptions}
            active={activeValues(clauses, "tag")}
            excluded={clauses.filter((c) => c.field === "tag" && c.neg).map((c) => c.value)}
            onExclude={(v) => toggleExclude("tag", v)}
            limit={15}
            emptyText="No tags here"
            onToggle={(v) => toggleFacet("tag", v)}
            onClear={() => setClauses(clearField(clauses, "tag"))}
          />
          <FacetGroup
            title="Volume"
            options={volOptions}
            active={activeValues(clauses, "vol")}
            allLabel="All parts"
            allCount={allCount("vol")}
            onToggle={(v) => toggleFacet("vol", v)}
            onClear={() => setClauses(clearField(clauses, "vol"))}
          />
          <FacetGroup
            title="Type"
            options={catOptions}
            active={activeValues(clauses, "cat")}
            allLabel="All types"
            allCount={allCount("cat")}
            onToggle={(v) => toggleFacet("cat", v)}
            onClear={() => setClauses(clearField(clauses, "cat"))}
          />
          <FacetGroup
            title="Characters"
            multi
            options={charOptions}
            active={activeValues(clauses, "char")}
            excluded={clauses.filter((c) => c.field === "char" && c.neg).map((c) => c.value)}
            onExclude={(v) => toggleExclude("char", v)}
            limit={10}
            emptyText="No characters tagged here"
            onToggle={(v) => toggleFacet("char", v)}
            onClear={() => setClauses(clearField(clauses, "char"))}
          />
          <FacetGroup
            title="Artist"
            options={artistOptions}
            active={artistActive}
            allLabel="Any artist"
            allCount={allCount("artist")}
            limit={8}
            emptyText={hasArtists ? "No credited artists here" : "No artist credits added yet"}
            onToggle={(v) => toggleFacet("artist", v)}
            onClear={() => setClauses(clearField(clauses, "artist"))}
          />
        </div>
      </aside>

      <section bind:this={resultsTop} class="min-w-0 scroll-mt-6" aria-label="Results">
        <!-- Toolbar: result count and sort -->
        <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <button
              type="button"
              class="btn btn-sm h-8 rounded-lg border border-white/12 bg-base-200/70 px-3 text-xs font-bold lg:hidden"
              aria-expanded={showFilters}
              onclick={() => (showFilters = !showFilters)}
            >
              <Icon icon="material-symbols:tune-rounded" class="size-4" />
              Filters{filterCount ? ` (${filterCount})` : ""}
            </button>
            <span class="tabular-nums text-base-content/85">
              {#if ordered.length > 0}
                {win.start + 1}–{win.end} of {ordered.length}
              {:else}
                No results
              {/if}
            </span>
            {#if hiddenCount > 0}
              <span class="inline-flex items-center gap-1 text-xs text-base-content/75">
                <Icon icon="material-symbols:visibility-off-outline-rounded" class="size-3.5" />
                {hiddenCount} hidden by the spoiler limit
              </span>
            {/if}
          </div>

          <div class="flex items-center gap-2">
            {#if sortMode === "random"}
              <button
                type="button"
                class="btn btn-ghost btn-sm h-8 rounded-lg px-2.5 text-xs"
                onclick={() => {
                  shuffleSeed += 1;
                  page = 1;
                }}
              >
                <Icon icon="material-symbols:shuffle-rounded" class="size-4" />
                Reshuffle
              </button>
            {/if}
            <div
              class="inline-flex h-8 items-center gap-0.5 rounded-lg border border-white/12 bg-base-200/70 p-0.5"
              role="radiogroup"
              aria-label="Layout"
            >
              {#each [["rows", "Rows", "material-symbols:dashboard-rounded"], ["grid", "Grid", "material-symbols:grid-view-rounded"]] as [mode, label, icon] (mode)}
                <button
                  type="button"
                  role="radio"
                  aria-checked={viewMode === mode}
                  title="{label}: {mode === 'grid' ? 'even cropped tiles' : 'whole images in full rows'}"
                  onclick={() => (viewMode = mode as "rows" | "grid")}
                  class="inline-flex h-7 items-center gap-1.5 rounded-md px-2 text-xs font-medium cursor-pointer {viewMode ===
                  mode
                    ? 'bg-white/10 text-base-content'
                    : 'text-base-content/75 hover:text-base-content'}"
                >
                  <Icon {icon} class="size-4" />
                  <span class="hidden sm:inline">{label}</span>
                </button>
              {/each}
            </div>
            <label class="flex items-center gap-2 text-xs text-base-content/75">
              Sort
              <select
                class="select select-sm h-8 min-h-8 w-auto rounded-lg border-white/12 bg-base-200/70 text-xs font-medium text-base-content"
                value={sortMode}
                onchange={(e) => {
                  sortMode = e.currentTarget.value as SortMode;
                  page = 1;
                }}
              >
                {#each SORT_MODES as mode (mode)}
                  <option value={mode}>{SORT_LABELS[mode]}</option>
                {/each}
              </select>
            </label>
          </div>
        </div>

        {#if entries.length === 0}
          <div
            class="flex flex-col items-center rounded-xl border border-white/10 bg-base-200/80 px-4 py-16 text-center"
          >
            <Icon icon="material-symbols:imagesmode-outline" class="mb-3 size-12 opacity-25" />
            <p class="font-bold opacity-80">No art for {book.title} yet</p>
            <p class="mt-1 max-w-md text-sm opacity-80">
              Images added to its chapters show up here automatically.
            </p>
            {#if bookId !== "orv"}
              <button
                type="button"
                class="btn btn-primary btn-soft btn-sm mt-5 rounded-lg"
                onclick={() => setBook("orv")}
              >
                Browse Omniscient Reader's Viewpoint
              </button>
            {/if}
          </div>
        {:else if ordered.length === 0}
          <div
            class="flex flex-col items-center rounded-xl border border-white/10 bg-base-200/80 px-4 py-16 text-center"
          >
            <Icon icon="tabler:ghost" class="mb-3 size-12 opacity-30" />
            <p class="font-bold opacity-80">Nothing matches</p>
            <p class="mt-1 text-sm opacity-80">
              Remove a filter above, or start over.
            </p>
            <button
              type="button"
              class="btn btn-primary btn-soft btn-sm mt-5 rounded-lg"
              onclick={clearAll}
            >
              Clear search
            </button>
          </div>
        {:else}
          {#snippet tile(item: Entry, i: number, shape: string)}
            {@const blurred = isItemBlurred(item)}
            {@const kind = item.kind !== "unsorted" ? KIND_MAP[item.kind] : null}
            {@const portrait = item.height > item.width}
                <button
                  type="button"
                  onclick={() => openCard(item, win.start + i)}
                  aria-label={blurred
                    ? `Reveal hidden ${item.volLabel} artwork`
                    : `Open ${item.caption}`}
                  class="group block h-full w-full overflow-hidden rounded-lg bg-base-200/80 text-left ring-1 ring-white/10 transition hover:ring-primary/50 focus-visible:outline-2 focus-visible:outline-primary cursor-pointer"
                >
                  <div class="relative overflow-hidden bg-base-300/80 {shape}">
                    {#if blurred}
                      <!-- The image is not requested until revealed -->
                      <div
                        class="absolute inset-0 flex flex-col items-center justify-center gap-1.5 p-3 text-center"
                      >
                        <Icon
                          icon="material-symbols:visibility-off-outline-rounded"
                          class="size-5 text-primary/80"
                        />
                        <span
                          class="text-[11px] font-mono uppercase tracking-wider text-base-content/85"
                        >
                          {item.spoiler ? "Lore spoiler" : `${volDisplay(volKey(item))} spoiler`}
                        </span>
                        <span class="text-[11px] text-base-content/70">Click to reveal</span>
                      </div>
                    {:else}
                      <img
                        src={item.src}
                        alt={item.caption}
                        width={item.width || undefined}
                        height={item.height || undefined}
                        loading="lazy"
                        decoding="async"
                        class="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.04] {portrait
                          ? 'object-top'
                          : 'object-center'}"
                      />
                    {/if}
                    {#if kind}
                      <span
                        class="absolute left-1.5 top-1.5 inline-flex items-center gap-1 rounded-md bg-black/65 px-1.5 py-0.5 text-[11px] font-mono uppercase tracking-wider text-white/90 backdrop-blur-sm"
                      >
                        <span
                          class="size-1.5 rounded-full {item.kind === 'official'
                            ? 'bg-info'
                            : 'bg-secondary'}"
                        ></span>
                        {kind.label}
                      </span>
                    {/if}
                    {#if !blurred}
                      <div
                        class="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/45 to-transparent px-2.5 pb-2 pt-8 transition-opacity duration-200 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-visible:opacity-100"
                      >
                        <p class="truncate text-xs font-semibold text-white">{item.caption}</p>
                        <p class="mt-0.5 truncate font-mono text-[11px] text-white/85">
                          {item.artist || "Artist unknown"} · {volDisplay(volKey(item))}{item.chapterSlug > 0
                            ? ` · Ch ${item.chapterSlug}`
                            : ""}
                        </p>
                      </div>
                    {/if}
                  </div>
                </button>
          {/snippet}

          {#if viewMode === "grid"}
            <ul
              class="grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6"
            >
              {#each pageItems as item, i (item.id)}
                <li>{@render tile(item, i, "aspect-[4/5]")}</li>
              {/each}
            </ul>
          {:else}
            <!-- Justified rows: each row spans the full width; images keep their shape -->
            <div bind:clientWidth={rowsWidth} class="flex flex-col" style="gap: {ROW_GAP}px;" role="list">
              {#each rows as row (`${row.start}-${row.end}`)}
                <div class="flex" style="gap: {ROW_GAP}px; height: {row.height}px;">
                  {#each pageItems.slice(row.start, row.end) as item, k (item.id)}
                    {@const ratio = clampRatio(item.width, item.height)}
                    <div
                      role="listitem"
                      class="min-w-0"
                      style={row.full
                        ? `flex: ${ratio} 1 0px;`
                        : `flex: none; width: ${ratio * row.height}px;`}
                    >
                      {@render tile(item, row.start + k, "h-full")}
                    </div>
                  {/each}
                </div>
              {/each}
            </div>
          {/if}

          {#if win.pages > 1}
            <nav class="mt-8 flex flex-wrap items-center justify-center gap-1" aria-label="Pages">
              <button
                type="button"
                class="btn btn-ghost btn-sm h-9 rounded-lg px-3"
                disabled={win.current === 1}
                onclick={() => goPage(win.current - 1)}
              >
                <Icon icon="material-symbols:chevron-left-rounded" class="size-4" />
                Prev
              </button>
              {#each pageList as p, i (`${p}-${i}`)}
                {#if p === "gap"}
                  <span class="px-1.5 text-base-content/70" aria-hidden="true">…</span>
                {:else}
                  <button
                    type="button"
                    aria-current={p === win.current ? "page" : undefined}
                    class="btn btn-sm h-9 min-w-9 rounded-lg px-2 tabular-nums {p === win.current
                      ? 'btn-primary'
                      : 'btn-ghost'}"
                    onclick={() => goPage(p)}
                  >
                    {p}
                  </button>
                {/if}
              {/each}
              <button
                type="button"
                class="btn btn-ghost btn-sm h-9 rounded-lg px-3"
                disabled={win.current === win.pages}
                onclick={() => goPage(win.current + 1)}
              >
                Next
                <Icon icon="material-symbols:chevron-right-rounded" class="size-4" />
              </button>
            </nav>
          {/if}
        {/if}
      </section>
    </div>

    <footer class="mt-12 text-center text-xs leading-relaxed text-base-content/70">
      Official artwork and community art. Artist credits are in
      <a
        href="https://github.com/Bittu5134/ORV-Reader/blob/main/license.md"
        target="_blank"
        rel="noopener noreferrer"
        class="link link-hover text-primary/80">license.md</a
      >. Missing a credit, or want your work removed?
      <a
        href="https://github.com/Bittu5134/ORV-Reader/issues"
        target="_blank"
        rel="noopener noreferrer"
        class="link link-hover text-primary/80">Open an issue</a
      >.
    </footer>
  </div>
</main>

<Lightbox
  {bookId}
  items={ordered}
  activeIndex={lightboxIndex}
  volume={null}
  getVolumeLabel={(item) => (item as Entry).volLabel ?? ""}
  isBlurred={isItemBlurred}
  onReveal={(item) => {
    revealed = { ...revealed, [item.id]: true };
  }}
  onFilterTag={(tag) => addFilter("tag", tag)}
  onFilterCharacter={(slug) => addFilter("char", slug)}
  characterName={charName}
  onFilterArtist={(artist) => addFilter("artist", artist)}
  onClose={() => (lightboxIndex = null)}
  onNavigate={(next) => (lightboxIndex = next)}
/>

<style>
  .custom-scrollbar {
    scrollbar-width: thin;
    scrollbar-color: rgba(255, 255, 255, 0.2) transparent;
  }
</style>
