<script lang="ts">
  import { page } from "$app/state";
  import { onMount } from "svelte";
  import Icon from "$lib/icons/Icon.svelte";
  import { loadToc, type TocEntry } from "$lib/toc";
  import { BOOKS, type BookId } from "$lib/books";
  import type { PageData } from "./$types";

  let { data }: { data: PageData } = $props();

  const bookSlug = $derived((page.params.book || "orv") as BookId);
  const book = $derived(BOOKS[bookSlug] ?? BOOKS.orv);

  // State
  let searchQuery = $state("");
  // The initial value is used for prerendering. The effect below handles
  // switching to another book, which reuses this component.
  // svelte-ignore state_referenced_locally
  let selectedTL = $state(data.defaultTL);
  $effect(() => {
    selectedTL = data.defaultTL;
  });
  let isReversed = $state(false);
  let continueData = $state<{ book: string; tl: string; slug: number } | null>(null);

  let synopsisModal: HTMLDialogElement;
  let tlSelectionModal: HTMLDialogElement;

  // Chapter lists: the default translation ships with the page. Others are
  // fetched the first time they are selected, then kept.
  let loadedTLs = $state<Record<string, TocEntry[]>>({});

  const chapters = $derived(
    selectedTL === data.defaultTL ? data.chapters : (loadedTLs[selectedTL] ?? []),
  );
  const defaultInfo = $derived(data.tls.find((t) => t.id === data.defaultTL));

  $effect(() => {
    const tl = selectedTL;
    if (tl === data.defaultTL || loadedTLs[tl]) return;
    loadToc(bookSlug, tl).then((rows) => {
      loadedTLs[tl] = rows;
    });
  });

  const filteredChapters = $derived.by(() => {
    const q = searchQuery.toLowerCase().trim();
    const list = chapters.filter(
      (ch) => ch.title.toLowerCase().includes(q) || ch.slug.toString().includes(q),
    );
    return isReversed ? [...list].reverse() : list;
  });

  onMount(() => {
    // Continue where the reader left off in this book
    const stored = localStorage.getItem("lastRead");
    if (stored) {
      try {
        const last = JSON.parse(stored);
        if (last.book === bookSlug && data.tls.some((t) => t.id === last.tl)) {
          continueData = last;
        }
      } catch (e) {
        console.error("Failed to parse reading history", e);
      }
    }
  });

  function handleReadClick(e: MouseEvent) {
    // With history, or a single translation, the link itself is enough
    if (continueData || data.tls.length < 2) return;
    e.preventDefault();
    tlSelectionModal.showModal();
  }

  const startHref = $derived(
    continueData
      ? `/read/${continueData.book}/${continueData.tl}/${continueData.slug}/`
      : `/read/${bookSlug}/${data.defaultTL}/${defaultInfo?.first ?? 1}/`,
  );
</script>

<svelte:head>
  <title>{book.title} | ORV-Reader</title>
  <meta name="description" content={book.synopsis} />
  <meta property="og:type" content="book" />
  <meta property="og:title" content={book.title} />
  <meta property="og:description" content={book.synopsis} />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content={book.title} />
  <meta name="twitter:description" content={book.synopsis} />
</svelte:head>

<main class="flex md:flex-row flex-col min-h-dvh">
  <aside
    class="md:h-dvh md:w-[35vw] w-full md:sticky md:top-0 flex flex-col items-center bg-black/45 backdrop-blur-sm border-b md:border-b-0 md:border-r border-white/20"
  >
    <div class="w-full flex flex-col items-center px-6 pt-16 md:pt-10 pb-4">
      <enhanced:img
        src={book.cover}
        alt="{book.title} cover"
        sizes="(min-width: 768px) 260px, 200px"
        class="w-48 md:w-64 rounded-[10%] shadow-2xl"
        fetchpriority="high"
      />
    </div>

    <div class="w-full px-6 md:px-8 flex gap-2 mb-5">
      <a
        href={startHref}
        onclick={handleReadClick}
        class="outline-btn grow"
        data-sveltekit-preload-data
      >
        {#if continueData}
          <Icon icon="material-symbols:resume" class="size-5" />
          Continue Reading
          <span class="opacity-70 font-normal">· Ch {continueData.slug}</span>
        {:else}
          <Icon icon="material-symbols:menu-book-outline-rounded" class="size-5" />
          Read
        {/if}
      </a>
      <a
        href={bookSlug === "side" ? "/gallery/" : `/gallery/?book=${bookSlug}`}
        class="outline-btn square"
        aria-label="Image Gallery"
        title="Image Gallery"
      >
        <Icon icon="material-symbols:imagesmode-outline" class="size-5" />
      </a>
      <a href="/download/" class="outline-btn square" aria-label="Download" title="Download EPUB">
        <Icon icon="material-symbols:download" class="size-5" />
      </a>
    </div>

    <div class="w-full px-6 md:px-8 space-y-1 text-sm text-white/85">
      <h1 class="text-xl md:text-2xl font-bold text-white leading-tight">{book.title}</h1>
      <p>Author: {book.author}</p>
      <p>Chapters: {defaultInfo?.chapters ?? data.chapters.length}</p>
      <p>Status: {book.status}</p>
      {#if data.tls.length > 1}
        <p>Translations: {data.tls.map((t) => t.label).join(", ")}</p>
      {/if}
    </div>

    <div class="grow w-full px-6 md:px-8 pt-4 pb-8 overflow-hidden">
      <div class="hidden md:block h-full overflow-y-auto pr-2">
        <p class="text-sm leading-relaxed opacity-85 whitespace-pre-line">{book.synopsis}</p>
      </div>
      <button
        class="md:hidden w-full text-left rounded-lg border border-white/20 bg-black/30 px-3 py-2"
        onclick={() => synopsisModal.showModal()}
      >
        <p class="line-clamp-2 text-xs italic opacity-85">{book.synopsis}</p>
      </button>
    </div>
  </aside>

  <dialog bind:this={synopsisModal} class="modal modal-bottom sm:modal-middle">
    <div class="modal-box bg-base-200">
      <form method="dialog">
        <button class="btn btn-sm btn-circle btn-ghost absolute right-2 top-2">✕</button>
      </form>
      <h3 class="text-lg font-bold mb-4">Synopsis</h3>
      <p class="text-sm leading-relaxed whitespace-pre-line opacity-90">{book.synopsis}</p>
    </div>
    <form method="dialog" class="modal-backdrop"><button>close</button></form>
  </dialog>

  <dialog bind:this={tlSelectionModal} class="modal modal-bottom sm:modal-middle">
    <div class="modal-box bg-base-200">
      <div class="flex justify-between items-center mb-6">
        <h3 class="font-bold text-lg flex items-center gap-2">
          <Icon icon="material-symbols:translate-rounded" class="size-5" />
          Choose a Translation
        </h3>
        <form method="dialog">
          <button class="btn btn-sm btn-circle btn-ghost">✕</button>
        </form>
      </div>
      <div class="flex flex-col gap-3">
        {#each data.tls as tl}
          <a
            href="/read/{bookSlug}/{tl.id}/{tl.first}/"
            class="btn btn-outline btn-lg justify-between h-auto py-4 group"
            onclick={() => tlSelectionModal.close()}
          >
            <div class="text-left">
              <div class="font-bold text-base flex items-center gap-2">
                {tl.label}
                {#if tl.id === data.defaultTL}
                  <span class="badge badge-primary badge-sm">Recommended</span>
                {/if}
              </div>
              <div class="text-xs opacity-80 font-normal mt-1">
                {tl.chapters} chapters{tl.translator ? ` · ${tl.translator}` : ""}
              </div>
              {#if tl.description}
                <div class="text-xs opacity-70 font-normal mt-1">{tl.description}</div>
              {/if}
            </div>
            <Icon
              icon="material-symbols:arrow-forward-rounded"
              class="size-6 group-hover:translate-x-1 transition-transform"
            />
          </a>
        {/each}
      </div>
    </div>
    <form method="dialog" class="modal-backdrop"><button>close</button></form>
  </dialog>

  <div class="md:w-[65vw] w-full min-h-dvh">
    <div
      class="w-full flex flex-row items-center gap-2 p-4 sticky top-0 z-10 bg-black/55 backdrop-blur-md border-b border-white/15"
    >
      <label class="input flex items-center gap-2 grow bg-black/40 border-white/40">
        <Icon icon="material-symbols:search-rounded" class="size-6 opacity-75" />
        <input
          type="search"
          bind:value={searchQuery}
          placeholder="Search for chapters"
          class="grow"
        />
      </label>

      <button
        class="btn btn-square btn-ghost border border-white/40"
        onclick={() => (isReversed = !isReversed)}
        aria-label="Reverse chapter order"
        title="Reverse chapter order"
      >
        <Icon
          icon="material-symbols:sort-rounded"
          class="size-6 transition-transform duration-300 {isReversed ? 'rotate-180' : ''}"
        />
      </button>

      {#if data.tls.length > 1}
        <select
          class="select w-auto bg-black/40 border-white/40"
          bind:value={selectedTL}
          aria-label="Translation"
        >
          {#each data.tls as tl}
            <option value={tl.id}>{tl.label}</option>
          {/each}
        </select>
      {/if}
    </div>

    <div class="w-full flex flex-col items-center gap-2 p-4">
      {#if filteredChapters.length > 0}
        {#each filteredChapters as ch}
          <a
            href="/read/{bookSlug}/{selectedTL}/{ch.slug}/"
            class="chapter-item"
          >
            <span class="truncate">{ch.title}</span>
            {#if ch.category}
              <span class="text-[11px] uppercase tracking-widest opacity-60 shrink-0">
                {ch.category}
              </span>
            {/if}
          </a>
        {/each}
      {:else}
        <div class="flex flex-col items-center justify-center py-20 opacity-40">
          <Icon icon="tabler:ghost" class="size-20" />
          <p class="text-xl font-bold">Chapter not found</p>
        </div>
      {/if}
    </div>
  </div>
</main>

<style>
  .outline-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    min-height: 2.75rem;
    padding: 0.5rem 1rem;
    font-weight: 600;
    color: white;
    border: 2px solid white;
    background: transparent;
    transition: background 0.25s ease;
  }

  .outline-btn.square {
    padding: 0.5rem 0.75rem;
  }

  .outline-btn:hover {
    background: rgba(255, 255, 255, 0.12);
  }

  .chapter-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    width: min(800px, 100%);
    padding: 0.75rem 1.25rem;
    color: white;
    border: 0.1em solid rgba(255, 255, 255, 0.85);
    border-radius: 1em;
    background: rgba(0, 0, 0, 0.35);
    transition:
      background 0.2s ease,
      transform 0.2s ease;
  }

  .chapter-item:hover {
    background: rgba(255, 255, 255, 0.12);
    transform: scale(1.01);
  }
</style>
