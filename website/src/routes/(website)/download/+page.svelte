<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";
  import { fade, fly } from "svelte/transition";
  import { BOOKS, BOOK_IDS, LIBRARY, RELEASES, type BookId } from "$lib/books";

  // One card per translation the build found (src/lib/library.json). The files
  // come from the latest GitHub release made by .github/workflows/generate-epub.yml:
  // <book>-<tl>.epub (Standard, EPUB 3) and <book>-<tl>-legacy.epub (EPUB 2).
  const archives = BOOK_IDS.filter((id) => LIBRARY[id]).map((id) => ({
    id,
    title: BOOKS[id].title,
    shortTitle: BOOKS[id].shortTitle,
    tls: Object.values(LIBRARY[id].tls).map((tl) => ({
      ...tl,
      recommended: tl.id === LIBRARY[id].defaultTl,
      downloads: {
        standard: `${RELEASES}/${tl.epub}.epub`,
        legacy: `${RELEASES}/${tl.epub}-legacy.epub`,
      },
    })),
  }));

  let selectedBook = $state<BookId>("orv");
  const activeData = $derived(archives.find((a) => a.id === selectedBook) ?? archives[0]);
</script>

<svelte:head>
  <title>Download EPUBs | ORV-Reader</title>
</svelte:head>

<div class="flex flex-col items-center justify-center min-h-dvh p-4 md:p-8">
  <div class="max-w-4xl w-full">
    <header class="text-center mb-12">
      <h1 class="text-3xl md:text-5xl font-bold mb-3 tracking-tight">
        Download EPUB
      </h1>
      <p class="text-base-content/80 max-w-lg mx-auto">
        Read every chapter offline, on your phone or e-reader. Choose the
        edition that suits your device.
      </p>
    </header>

    <div class="flex justify-center mb-8">
      <div
        class="bg-base-300/80 p-1 rounded-xl inline-flex gap-1 border border-white/5 backdrop-blur-sm"
      >
        {#each archives as a}
          <button
            class="px-5 py-2.5 rounded-lg text-sm font-bold transition-all duration-200 flex items-center gap-2
            {selectedBook === a.id
              ? 'bg-primary text-primary-content shadow-md'
              : 'hover:bg-white/5 text-base-content/85'}"
            onclick={() => (selectedBook = a.id)}
          >
            <Icon icon="game-icons:book-cover" class="size-5" />
            {a.shortTitle}
          </button>
        {/each}
      </div>
    </div>

    {#key selectedBook}
      <div
        in:fly={{ y: 20, duration: 300, delay: 100 }}
        out:fade={{ duration: 150 }}
        class="grid gap-6"
      >
        {#each activeData.tls as tl}
          <div
            class="group relative overflow-hidden rounded-2xl border border-white/10 bg-base-200/80 shadow-xl transition-all hover:border-white/20 hover:shadow-2xl hover:bg-base-200/80"
          >
            <div
              class="absolute inset-0 bg-linear-to-br from-sky-900/40 to-black/60 opacity-0 group-hover:opacity-10 transition-opacity duration-500"
            ></div>

            <div
              class="relative p-6 md:p-8 flex flex-col md:flex-row gap-8 items-start"
            >
              <div class="flex-1 space-y-3">
                <div class="flex items-center gap-3">
                  <span
                    class="badge badge-primary badge-outline font-mono text-xs font-bold tracking-widest"
                    >EPUB</span
                  >
                  {#if tl.recommended}
                    <span
                      class="badge badge-success badge-soft text-xs font-bold"
                      >RECOMMENDED</span
                    >
                  {/if}
                </div>

                <h2 class="text-2xl font-bold text-white">{tl.label}</h2>
                <div
                  class="flex items-center gap-2 text-xs font-mono opacity-75 uppercase tracking-wider"
                >
                  <Icon icon="mdi:translate" class="size-4" />
                  <span>Trans. by {tl.translator}</span>
                </div>
                <p class="text-base-content/85 leading-relaxed text-sm pt-2">
                  {tl.description ||
                    `${activeData.title}: ${tl.chapters} chapters, about ${Math.round(tl.words / 1000).toLocaleString("en")}k words.`}
                </p>
              </div>

              <div class="w-full md:w-80 flex flex-col gap-3 shrink-0">
                <a
                  href={tl.downloads.standard}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="btn h-auto py-3 px-4 border-none bg-linear-to-r from-primary/90 to-primary text-white hover:brightness-110 shadow-lg shadow-primary/20 flex items-center justify-between group/btn"
                >
                  <div class="text-left">
                    <div class="font-bold flex items-center gap-2">
                      Standard Edition
                      <Icon
                        icon="mdi:star-four-points"
                        class="size-3 text-yellow-300"
                      />
                    </div>
                    <div class="text-xs opacity-90 font-normal">
                      High-Res Images • Modern Styling
                    </div>
                  </div>
                  <Icon
                    icon="mdi:download"
                    class="size-6 opacity-85 group-hover/btn:translate-y-1 transition-transform"
                  />
                </a>

                <a
                  href={tl.downloads.legacy}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="btn h-auto py-3 px-4 btn-outline border-base-content/20 hover:bg-base-content/5 hover:border-base-content/30 text-base-content flex items-center justify-between group/btn"
                >
                  <div class="text-left">
                    <div
                      class="font-bold flex items-center gap-2 text-base-content/90"
                    >
                      Legacy Edition
                      <Icon icon="mdi:tablet" class="size-4 opacity-75" />
                    </div>
                    <div class="text-xs opacity-90 font-normal">
                      B&W Images • EPUB2 • Old Devices
                    </div>
                  </div>
                  <Icon
                    icon="mdi:download-outline"
                    class="size-6 opacity-65 group-hover/btn:translate-y-1 transition-transform"
                  />
                </a>
              </div>
            </div>
          </div>
        {/each}
      </div>
    {/key}

    <footer class="mt-16 text-center space-y-4">
      <p class="text-xs text-base-content/70 max-w-md mx-auto">
        Note: Files are hosted securely on GitHub. If you experience issues with
        the "Standard" version on older devices (Kindle PPW3 or older), please
        try the "Legacy" version.
      </p>
    </footer>
  </div>
</div>
