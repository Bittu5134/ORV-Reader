<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";
  import { goto } from "$app/navigation";
  import { loadToc, type TocEntry } from "$lib/toc";
  import { THEMES, RICH_TEXT } from "$lib/reader/settings";
  import { REPO } from "$lib/books";

  type Tl = { id: string; label: string; hasChapter: boolean };
  let {
    prefs,
    bookSlug,
    tls,
    chapterSlug,
    currentTL,
    navState = $bindable(),
  }: {
    prefs: any;
    bookSlug: string;
    tls: Tl[];
    chapterSlug: string;
    currentTL: string;
    navState: { searchQuery: string; selectedTL: string };
  } = $props();

  /** Same chapter in another translation, or its first chapter when it has no such chapter. */
  async function switchTranslation(tl: string) {
    if (tl === currentTL) return;
    const target = tls.find((t) => t.id === tl);
    if (target?.hasChapter) {
      goto(`/read/${bookSlug}/${tl}/${chapterSlug}/`);
      return;
    }
    const list = await loadToc(bookSlug, tl);
    goto(list.length ? `/read/${bookSlug}/${tl}/${list[0].slug}/` : `/book/${bookSlug}/`);
  }

  // State
  let modals = $state({
    chapter: null as HTMLDialogElement | null,
    settings: null as HTMLDialogElement | null,
    edit: null as HTMLDialogElement | null,
    download: null as HTMLDialogElement | null,
  });
  // A dialog's contents are only rendered after it is first opened. This keeps
  // them out of the prerendered chapter HTML. Once opened they stay mounted.
  let rendered = $state({ chapter: false, settings: false });

  // --- Chapter list (TOC) ---
  // Loaded through the shared helper in $lib/toc (cached per book and translation).
  let tocOpen = $state(false);
  let tocChapters = $state<TocEntry[]>([]);
  let tocKey = $state("");
  let loadedKey = "";

  async function syncToc(book: string, tl: string) {
    const key = `${book}-${tl}`;
    if (loadedKey === key) return;
    const list = await loadToc(book, tl);
    if (`${bookSlug}-${navState.selectedTL}` !== key) return;
    loadedKey = key;
    tocChapters = list;
    tocKey = key;
  }

  $effect(() => {
    if (tocOpen) syncToc(bookSlug, navState.selectedTL);
  });

  // --- Constants: Fonts ---
  // Bundled with the site (src/app.css)
  const BOOK_FONTS = ["Bookerly", "Alegreya", "EB Garamond", "Crimson Pro"];

  // The old reader's font list
  const SYSTEM_FONTS = [
    "Verdana",
    "system-ui",
    "Arial",
    "Georgia",
    "Times New Roman",
    "Trebuchet MS",
    "Courier New",
    "Tahoma",
    "Lucida Sans Unicode",
    "Arial Black",
    "Impact",
    "sans-serif",
    "serif",
  ];

  const KEYBINDS = [
    { keys: ["N", "→"], label: "Next Chapter" },
    { keys: ["P", "←"], label: "Previous Chapter" },
    { keys: ["T"], label: "Contents" },
    { keys: ["S"], label: "Settings" },
    { keys: ["E"], label: "Edit Chapter" },
    { keys: ["D"], label: "Download" },
    { keys: ["C"], label: "Comments" },
    { keys: ["F"], label: "Fullscreen" },
    { keys: ["H"], label: "Book Home" },
    { keys: ["Esc"], label: "Close Modal" },
  ];

  // Logic
  const chapterList = $derived.by(() => {
    if (tocKey !== `${bookSlug}-${navState.selectedTL}`) return [];
    const q = navState.searchQuery.toLowerCase();
    return tocChapters.filter(
      (ch) => ch.title.toLowerCase().includes(q) || ch.slug.includes(q),
    );
  });

  function closeModals() {
    modals.chapter?.close();
    modals.settings?.close();
    modals.edit?.close();
    modals.download?.close();
  }

  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      closeModals();
      document.documentElement.requestFullscreen().catch(console.error);
    } else {
      document.exitFullscreen().catch(console.error);
    }
  }

  // Exports
  export const closeAllModals = closeModals;

  export const openTOC = () => {
    if (modals.chapter?.open) {
      modals.chapter.close();
      return;
    }
    closeModals();
    rendered.chapter = true;
    modals.chapter?.showModal();
    tocOpen = true;
    setTimeout(() => {
      modals.chapter
        ?.querySelector(".btn-primary")
        ?.scrollIntoView({ block: "center" });
    }, 0);
  };
  export const openSettings = () => {
    if (modals.settings?.open) {
      modals.settings.close();
      return;
    }
    closeModals();
    rendered.settings = true;
    modals.settings?.showModal();
  };
  export const openDownload = () => {
    if (modals.download?.open) {
      modals.download.close();
      return;
    }
    closeModals();
    modals.download?.showModal();
  };
  export const openEdit = () => {
    if (modals.edit?.open) {
      modals.edit.close();
      return;
    }
    closeModals();
    modals.edit?.showModal();
  };
</script>

{#if prefs.config.navbarVisible}
  <nav
    class="reader-chrome flex w-full items-center gap-1 sm:gap-3 bg-base-300 px-2 sm:px-4 py-1.5 z-50 {prefs
      .config.navbarSticky
      ? 'sticky top-0'
      : 'relative'}"
  >
    <div class="tooltip tooltip-bottom mr-auto" data-tip="Book (H)">
      <a href="/book/{bookSlug}/" class="btn btn-ghost btn-square" aria-label="Back to the book">
        <Icon icon="material-symbols:arrow-back-rounded" class="size-7" />
      </a>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Chapters (T)">
      <button onclick={openTOC} class="btn btn-ghost btn-square" aria-label="Chapters">
        <Icon icon="lucide:table-of-contents" class="size-6" />
      </button>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Comments (C)">
      <button
        onclick={() => {
          if (typeof window !== "undefined") {
            window.dispatchEvent(new CustomEvent("open-comments"));
          }
          document.getElementById("comments")?.scrollIntoView({ behavior: "smooth" });
        }}
        class="btn btn-ghost btn-square"
        aria-label="Comments"
      >
        <Icon icon="iconamoon:comment" class="size-6" />
      </button>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Download (D)">
      <button onclick={openDownload} class="btn btn-ghost btn-square" aria-label="Download">
        <Icon icon="material-symbols:download" class="size-6" />
      </button>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Edit (E)">
      <button onclick={openEdit} class="btn btn-ghost btn-square" aria-label="Edit chapter">
        <Icon icon="material-symbols:edit-outline-rounded" class="size-6" />
      </button>
    </div>

    <div class="tooltip tooltip-bottom hidden sm:block" data-tip="Fullscreen (F)">
      <button onclick={toggleFullscreen} class="btn btn-ghost btn-square" aria-label="Fullscreen">
        <Icon icon="material-symbols:fullscreen" class="size-6" />
      </button>
    </div>

    <div class="tooltip tooltip-bottom tooltip-left" data-tip="Settings (S)">
      <button onclick={openSettings} class="btn btn-ghost btn-square" aria-label="Settings">
        <Icon icon="material-symbols:settings-outline-rounded" class="size-6" />
      </button>
    </div>
  </nav>
{:else}
  <button
    class="reader-chrome fixed top-4 right-4 z-50 btn btn-circle btn-ghost bg-base-300 shadow-md"
    onclick={() => (prefs.config.navbarVisible = true)}
    aria-label="Show navigation bar"
    title="Show navigation bar"
  >
    <Icon icon="material-symbols:menu-rounded" class="size-6" />
  </button>
{/if}

<dialog
  bind:this={modals.chapter}
  data-navbar-modal
  class="modal modal-bottom sm:modal-middle"
  onclose={() => (tocOpen = false)}
>
  <div
    class="modal-box bg-base-100 p-0 rounded-t-2xl sm:rounded-box max-h-[80vh] flex flex-col"
  >
    {#if rendered.chapter}
      <div
        class="sticky top-0 z-10 bg-base-100/95 backdrop-blur border-b border-base-content/10 p-4 space-y-3"
      >
        <div class="flex justify-between items-center">
          <h3 class="font-bold text-lg text-primary">Chapters</h3>
          <form method="dialog">
            <button class="btn btn-sm btn-circle btn-ghost">✕</button>
          </form>
        </div>
        <div class="flex gap-2">
          <input
            type="search"
            bind:value={navState.searchQuery}
            placeholder="Search..."
            class="input input-bordered input-sm grow rounded-btn focus:input-primary"
          />
          <select
            class="select select-bordered select-sm rounded-btn focus:select-primary"
            bind:value={navState.selectedTL}
          >
            {#each tls as tl}
              <option value={tl.id}>{tl.label}</option>
            {/each}
          </select>
        </div>
      </div>

      <div class="overflow-y-auto p-2">
        {#if chapterList.length > 0}
          {#each chapterList as ch}
            <a
              href="/read/{bookSlug}/{navState.selectedTL}/{ch.slug}"
              class="btn btn-sm justify-start w-full font-normal border-none mb-1 rounded-btn {chapterSlug ==
              ch.slug
                ? 'btn-primary btn-soft'
                : 'btn-ghost'}"
              onclick={() => modals.chapter?.close()}
            >
              <span class="w-10 font-mono text-xs opacity-50">#{ch.slug}</span>
              <span class="truncate">{ch.title}</span>
            </a>
          {/each}
        {:else}
          <p class="py-10 text-center text-sm opacity-50">
            No matching chapters found.
          </p>
        {/if}
      </div>
    {/if}
  </div>
  <form method="dialog" class="modal-backdrop"><button>close</button></form>
</dialog>

<dialog
  bind:this={modals.settings}
  data-navbar-modal
  class="modal sm:modal-middle modal-bottom"
>
  <div class="modal-box bg-base-100 rounded-box">
    {#if rendered.settings}
      <div
        class="flex justify-between items-center mb-6 border-b border-base-content/10 pb-4"
      >
        <h3 class="font-bold text-lg flex items-center gap-2 text-primary">
          <Icon icon="material-symbols:settings-outline-rounded" /> Settings
        </h3>
        <div class="flex gap-2">
          <button
            class="btn btn-xs btn-ghost text-error rounded-btn"
            onclick={() => prefs.reset()}>Reset</button
          >
          <form method="dialog">
            <button class="btn btn-sm btn-circle btn-ghost">✕</button>
          </form>
        </div>
      </div>

      <div class="grid md:grid-cols-2 gap-8">
        <div class="space-y-4">
          <h4 class="text-xs font-bold opacity-50 uppercase tracking-widest">
            Appearance
          </h4>

          <div class="form-control">
            <label for="reader-theme-select" class="label"
              ><span class="label-text">Theme</span></label
            >
            <select
              id="reader-theme-select"
              class="select select-bordered select-sm w-full rounded-btn focus:select-primary"
              bind:value={prefs.config.theme}
            >
              {#each THEMES as t}
                <option value={t.id}>{t.label}</option>
              {/each}
            </select>
          </div>

          <div class="form-control">
            <label for="reader-font-select" class="label"
              ><span class="label-text">Font</span></label
            >
            <select
              id="reader-font-select"
              class="select select-bordered select-sm w-full rounded-btn focus:select-primary"
              bind:value={prefs.config.font}
            >
              <optgroup label="Book Fonts">
                {#each BOOK_FONTS as f}
                  <option value={f} style="font-family: {f}">{f}</option>
                {/each}
              </optgroup>
              <optgroup label="System Fonts">
                {#each SYSTEM_FONTS as f}
                  <option value={f} style="font-family: {f}">{f}</option>
                {/each}
              </optgroup>
            </select>
          </div>

          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-primary toggle-sm"
                bind:checked={prefs.config.solidBackground}
              />
              <span class="label-text">Solid Background</span>
            </label>
          </div>

          {#if tls.length > 1}
            <div class="form-control">
              <label for="reader-tl-select" class="label"
                ><span class="label-text">Translation</span></label
              >
              <select
                id="reader-tl-select"
                class="select select-bordered select-sm w-full rounded-btn focus:select-primary"
                value={currentTL}
                onchange={(e) => switchTranslation(e.currentTarget.value)}
              >
                {#each tls as tl}
                  <option value={tl.id}>{tl.label}</option>
                {/each}
              </select>
            </div>
          {/if}

          <div class="divider my-2"></div>
          <h4 class="text-xs font-bold opacity-50 uppercase tracking-widest">
            Rich Text
          </h4>
          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-primary toggle-sm"
                bind:checked={prefs.config.richText}
              />
              <span class="label-text">Rich Text Features</span>
            </label>
          </div>
          {#each RICH_TEXT as rt}
            <div class="flex items-center justify-between gap-3">
              <label for="rt-{rt.key}" class="text-sm opacity-85">{rt.label}</label>
              <select
                id="rt-{rt.key}"
                class="select select-bordered select-xs w-36 rounded-btn focus:select-primary"
                bind:value={prefs.config.rt[rt.key]}
                disabled={!prefs.config.richText}
              >
                {#each rt.options as [value, label]}
                  <option {value}>{label}</option>
                {/each}
              </select>
            </div>
          {/each}

          <div class="hidden md:block">
            <div class="divider my-2"></div>
            <h4
              class="text-xs font-bold opacity-50 uppercase tracking-widest mb-2"
            >
              Keyboard Shortcuts
            </h4>
            <div class="space-y-1.5 text-xs">
              {#each KEYBINDS as kb}
                <div class="flex items-center justify-between gap-2">
                  <span class="opacity-75">{kb.label}</span>
                  <span
                    class="inline-flex items-center gap-1 shrink-0 font-mono"
                  >
                    {#each kb.keys as k, i}
                      {#if i > 0}<span class="opacity-40">/</span>{/if}
                      <kbd class="kbd kbd-xs">{k}</kbd>
                    {/each}
                  </span>
                </div>
              {/each}
            </div>
          </div>
        </div>

        <div class="space-y-4">
          <h4 class="text-xs font-bold opacity-50 uppercase tracking-widest">
            Readability
          </h4>
          <div class="grid grid-cols-2 gap-4">
            <div class="form-control">
              <label for="reader-font-size" class="label text-xs"
                >Size ({prefs.config.fontSize}px)</label
              >
              <input
                id="reader-font-size"
                type="range"
                min="12"
                max="32"
                class="range range-xs range-primary"
                bind:value={prefs.config.fontSize}
              />
            </div>
            <div class="form-control">
              <label for="reader-line-height" class="label text-xs"
                >Height ({prefs.config.lineHeight})</label
              >
              <input
                id="reader-line-height"
                type="range"
                min="1.2"
                max="2.5"
                step="0.1"
                class="range range-xs range-secondary"
                bind:value={prefs.config.lineHeight}
              />
            </div>
          </div>
          <div class="form-control">
            <label for="reader-font-weight" class="label text-xs"
              >Weight ({prefs.config.fontWeight})</label
            >
            <input
              id="reader-font-weight"
              type="range"
              min="300"
              max="900"
              step="25"
              class="range range-xs range-accent"
              bind:value={prefs.config.fontWeight}
            />
          </div>
          <div class="join w-full">
            {#each ["left", "center", "right", "justify"] as align}
              <button
                class="join-item btn btn-xs grow {prefs.config.textAlign ===
                align
                  ? 'btn-primary'
                  : 'btn-ghost bg-base-200'}"
                aria-label="Align text {align}"
                title="Align {align}"
                onclick={() => (prefs.config.textAlign = align)}
              >
                <Icon icon="material-symbols:format-align-{align}" />
              </button>
            {/each}
          </div>
          <div class="flex flex-col gap-1 pt-2">
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-primary toggle-sm"
                  bind:checked={prefs.config.indent}
                />
                <span class="label-text">Indent Paragraphs</span>
              </label>
            </div>
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-secondary toggle-sm"
                  bind:checked={prefs.config.hyphens}
                />
                <span class="label-text">Auto-Hyphenation</span>
              </label>
            </div>
          </div>

          <div class="divider my-2"></div>
          <h4 class="text-xs font-bold opacity-50 uppercase tracking-widest">
            Interface
          </h4>

          <button
            class="btn btn-outline btn-primary btn-sm w-full rounded-btn"
            onclick={toggleFullscreen}
          >
            <Icon icon="material-symbols:fullscreen" class="size-5" /> Toggle Fullscreen
          </button>

          <div class="flex flex-col gap-1">
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-sm toggle-accent"
                  bind:checked={prefs.config.navbarSticky}
                />
                <span class="label-text">Sticky Navbar</span>
              </label>
            </div>
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-sm toggle-accent"
                  bind:checked={prefs.config.navbarVisible}
                />
                <span class="label-text">Show Navbar</span>
              </label>
            </div>
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-sm toggle-accent"
                  bind:checked={prefs.config.showBottomBanner}
                />
                <span class="label-text">Info Banner</span>
              </label>
            </div>
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-sm toggle-accent"
                  bind:checked={prefs.config.showComments}
                />
                <span class="label-text">Show Comments</span>
              </label>
            </div>
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-sm toggle-accent"
                  bind:checked={prefs.config.showWordCount}
                />
                <span class="label-text">Word Count</span>
              </label>
            </div>
            <div class="form-control">
              <label class="label cursor-pointer justify-start gap-3">
                <input
                  type="checkbox"
                  class="toggle toggle-sm toggle-accent"
                  bind:checked={prefs.config.keepAwake}
                />
                <span class="label-text">Keep Screen On</span>
              </label>
            </div>
          </div>
        </div>
      </div>
    {/if}
  </div>
  <form method="dialog" class="modal-backdrop"><button>close</button></form>
</dialog>

<dialog
  bind:this={modals.edit}
  data-navbar-modal
  class="modal modal-bottom sm:modal-middle"
>
  <div class="modal-box bg-base-100 rounded-box">
    <form method="dialog">
      <button class="btn btn-sm btn-circle btn-ghost absolute right-2 top-2"
        >✕</button
      >
    </form>
    <h3 class="font-bold text-lg mb-4 text-primary">Edit This Chapter</h3>
    <div class="flex flex-col gap-3">
      <a
        href="{REPO}/edit/main/chapters/{bookSlug}/{currentTL}/{String(chapterSlug).padStart(4, '0')}.md"
        target="_blank"
        rel="noopener noreferrer"
        class="btn btn-primary w-full rounded-btn"
      >
        <Icon icon="mdi:github" class="size-5 mr-2" /> Edit on GitHub
      </a>
      <a
        href="{REPO}/blob/main/contributing.md#-chapter-file-format"
        target="_blank"
        rel="noopener noreferrer"
        class="btn btn-outline w-full rounded-btn"
      >
        <Icon icon="mdi:markdown" class="size-5 mr-2" /> Formatting Guide
      </a>
      <a
        href="{REPO}/blob/main/contributing.md"
        target="_blank"
        rel="noopener noreferrer"
        class="btn btn-outline w-full rounded-btn"
      >
        <Icon icon="mdi:book-open-page-variant" class="size-5 mr-2" /> Contribution Guide
      </a>
    </div>
  </div>
  <form method="dialog" class="modal-backdrop"><button>close</button></form>
</dialog>

<dialog bind:this={modals.download} data-navbar-modal class="modal modal-bottom sm:modal-middle">
  <div class="modal-box bg-base-100 rounded-box">
    <form method="dialog">
      <button class="btn btn-sm btn-circle btn-ghost absolute right-2 top-2">✕</button>
    </form>
    <h3 class="font-bold text-lg mb-4 text-primary">Download</h3>
    <div class="flex flex-col gap-3">
      <a href="/download/" class="btn btn-primary w-full rounded-btn">
        <Icon icon="mdi:download" class="size-5 mr-2" /> Download Full EPUB
      </a>
      <button
        class="btn btn-outline w-full rounded-btn"
        onclick={() => {
          closeModals();
          setTimeout(() => window.print(), 50);
        }}
      >
        <Icon icon="material-symbols:print-outline-rounded" class="size-5 mr-2" /> Print This Chapter
      </button>
    </div>
  </div>
  <form method="dialog" class="modal-backdrop"><button>close</button></form>
</dialog>
