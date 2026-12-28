<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";
  import { page } from "$app/state";
  import { DISCORD, REPO } from "$lib/books";

  // Where the chapter sits in its translation (1-based) and how many there are
  let { position = 0, total = 0 }: { position?: number; total?: number } = $props();

  // State
  let activeId = $state("");
  let ratioytUrl = $state("https://ratioyt.bittu.dev/");
  let rulesModal: HTMLDialogElement;

  // Weights from the old reader, plus the LOTM-Reader engine's tip banners
  const BANNERS = [
    { id: "ratioyt", weight: 45 },
    { id: "donate", weight: 30 },
    { id: "discord", weight: 15 },
    { id: "lotm", weight: 10 },
    { id: "download", weight: 2 },
    { id: "github", weight: 2 },
    { id: "keybinds", weight: 1 },
    { id: "formatting", weight: 1 },
    { id: "none", weight: 0 },
  ];

  function getRatioYTUrl(ua: string) {
    if (/Firefox/i.test(ua)) {
      return "https://addons.mozilla.org/en-US/firefox/addon/ratioyt/";
    }
    if (/Chrome/i.test(ua)) {
      return "https://chromewebstore.google.com/detail/ratioyt/ibdoandiabkbigbpjmlgpmndndnjnjkm";
    }
    return "https://ratioyt.bittu.dev/";
  }

  function getWeightedBanner() {
    const totalWeight = BANNERS.reduce((sum, item) => sum + item.weight, 0);
    let random = Math.random() * totalWeight;

    for (const banner of BANNERS) {
      if (random < banner.weight) return banner.id;
      random -= banner.weight;
    }
    return BANNERS[0].id;
  }

  $effect(() => {
    const _ = page.url.href;
    const ua = typeof navigator !== "undefined" ? navigator.userAgent : "";
    const isMobile =
      /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(ua);

    ratioytUrl = getRatioYTUrl(ua);

    // As on the old reader: the Discord banner on the first five chapters,
    // the donation banner on the last five, a random one in between
    if (position > 0 && position <= 5) {
      activeId = "discord";
      return;
    }
    if (total > 0 && position > total - 5) {
      activeId = "donate";
      return;
    }
    let picked: string;
    do {
      picked = getWeightedBanner();
    } while (isMobile && (picked === "ratioyt" || picked === "keybinds"));
    activeId = picked;
  });
</script>

{#if activeId}
  <div
    class="flex justify-center pb-8 px-4 opacity-75 hover:opacity-100 transition-all duration-300"
  >
    <div
      class="w-full max-w-3xl rounded-box border bg-base-200/80 px-5 py-4 {activeId ===
      'ratioyt'
        ? 'border-red-500/40 shadow-sm shadow-red-500/10'
        : 'border-base-content/10'}"
    >
      {#if activeId === "ratioyt"}
        {@render ratioytBanner()}
      {:else if activeId === "discord"}
        {@render discordBanner()}
      {:else if activeId === "github"}
        {@render githubBanner()}
      {:else if activeId === "donate"}
        {@render donateBanner()}
      {:else if activeId === "keybinds"}
        {@render keybindsBanner()}
      {:else if activeId === "formatting"}
        {@render formattingBanner()}
      {:else if activeId === "download"}
        {@render downloadBanner()}
      {:else if activeId === "lotm"}
        {@render lotmBanner()}
      {:else if activeId === "none"}
        <br />
      {/if}
    </div>
  </div>
{/if}

{#snippet discordBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="ic:baseline-discord" class="text-[#5865F2] size-5" />
        Report issues on our Discord server!
      </p>
      <p class="text-sm opacity-70 mt-1">
        Connect with the community, share theories, and get notified about new
        chapters.
      </p>
    </div>
    <a
      href={DISCORD}
      target="_blank"
      rel="noopener noreferrer"
      class="btn btn-sm gap-2 px-4 rounded-lg bg-[#5865F2]/90 hover:bg-[#5865F2] text-white border-0 shadow-xs hover:shadow-sm transition-all whitespace-nowrap shrink-0"
    >
      <Icon icon="ic:baseline-discord" class="size-4" />
      <span>Join Server</span>
    </a>
  </div>
{/snippet}

{#snippet githubBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="mdi:github" class="size-5" />
        Open Source
      </p>
      <p class="text-sm opacity-70 mt-1">
        Intrested in the code? Want to add a feature? Check out the repo!
      </p>
    </div>
    <div class="flex gap-2">
      <a
        href={REPO}
        target="_blank"
        class="btn btn-sm btn-neutral"
      >
        <Icon icon="mdi:star-outline" class="size-4" /> Star
      </a>
      <a
        href="https://github.com/Bittu5134/"
        target="_blank"
        class="btn btn-sm btn-outline"
      >
        Developer
      </a>
    </div>
  </div>
{/snippet}

{#snippet donateBanner()}
  <div
    class="flex flex-col lg:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="mdi:heart" class="text-orange-500 size-5" />
        This site is maintained by readers like you!
      </p>
      <p class="text-xs opacity-60 mt-1">
        Hosting and domain costs are funded entirely through community donations.
      </p>
    </div>

    <div class="flex flex-wrap justify-center gap-3">
      <a
        href="https://www.patreon.com/cw/LazyBittu"
        target="_blank"
        rel="noopener noreferrer"
        class="btn btn-sm bg-[#ffb74d] hover:bg-[#ffa726] text-[#1a1a2e] border-0 min-w-32"
      >
        <Icon icon="mdi:patreon" class="size-4" /> Patreon
      </a>

      <a
        href="/donate"
        target="_blank"
        class="btn btn-sm bg-orange-500 hover:bg-orange-600 text-white border-0 min-w-32"
      >
        <Icon icon="mdi:coffee" class="size-4" /> Donate
      </a>
    </div>
  </div>
{/snippet}

{#snippet keybindsBanner()}
  <div class="flex flex-col items-center gap-3 py-1">
    <p class="text-sm font-bold uppercase tracking-widest opacity-40">
      Keyboard Shortcuts
    </p>
    <div class="flex flex-wrap justify-center gap-3 text-xs font-mono">
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">N</kbd> / <kbd class="kbd kbd-xs">→</kbd> Next
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">P</kbd> / <kbd class="kbd kbd-xs">←</kbd> Prev
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">F</kbd> Fullscreen
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">T</kbd> Chapter List
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">S</kbd> Settings
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">C</kbd> Comments
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">H</kbd> Home
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">E</kbd> Edit
      </div>
    </div>
  </div>
{/snippet}

{#snippet formattingBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="mdi:markdown" class="opacity-70 size-5" />
        Comment Guidelines
      </p>
      <p class="text-xs opacity-60 mt-1">
        Supports Markdown: <span class="font-bold">**bold**</span>,
        <span class="italic">*italics*</span>, and <code>`code`</code>.
      </p>
    </div>
    <button
      onclick={() => rulesModal?.showModal()}
      class="btn btn-sm btn-outline min-w-[120px]"
    >
      Read Rules
    </button>
  </div>
{/snippet}

{#snippet downloadBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="mdi:cloud-download" class="text-success size-5" />
        Read Offline
      </p>
      <p class="text-xs opacity-60 mt-1">
        Download this book as an EPUB to read on your e-reader or tablet.
      </p>
    </div>
    <a href="/download" class="btn btn-sm btn-success border-0 min-w-30">
      <Icon icon="mdi:download" class="size-4" /> Download
    </a>
  </div>
{/snippet}

<dialog bind:this={rulesModal} class="modal modal-bottom sm:modal-middle">
  <div class="modal-box bg-base-100 max-w-lg">
    <form method="dialog">
      <button class="btn btn-sm btn-circle btn-ghost absolute right-2 top-2"
        >✕</button
      >
    </form>

    <h3 class="font-bold text-lg mb-4 flex items-center gap-2">
      <Icon icon="mdi:book-open-page-variant" class="text-primary" />
      Chat Rules & Formatting
    </h3>

    <div class="alert alert-warning mb-6 p-3 rounded-lg">
      <Icon icon="mdi:alert-octagon" class="size-6" />
      <div class="text-sm">
        <h4 class="font-bold">No Spoilers Allowed!</h4>
        <p class="text-xs opacity-80">
          Please keep chapter discussions spoiler-free.
        </p>
        <div class="mt-2 flex gap-2">
          <a
            href={DISCORD}
            target="_blank"
            class="link link-hover text-xs font-bold flex items-center gap-1"
          >
            <Icon icon="ic:baseline-discord" /> Discuss on Discord
          </a>
          <a
            href="https://www.reddit.com/r/OmniscientReader/"
            target="_blank"
            class="link link-hover text-xs font-bold flex items-center gap-1"
          >
            <Icon icon="mdi:reddit" /> Visit Subreddit
          </a>
        </div>
      </div>
    </div>

    <div class="space-y-4">
      <h4
        class="text-sm font-bold uppercase tracking-widest opacity-50 border-b border-base-content/10 pb-1"
      >
        Markdown Guide
      </h4>

      <div class="overflow-x-auto">
        <table class="table table-xs w-full">
          <thead>
            <tr>
              <th>Style</th>
              <th>Syntax</th>
              <th>Output</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Bold</td>
              <td class="font-mono text-xs">**text**</td>
              <td class="font-bold">text</td>
            </tr>
            <tr>
              <td>Italics</td>
              <td class="font-mono text-xs">*text*</td>
              <td class="italic">text</td>
            </tr>
            <tr>
              <td>Code</td>
              <td class="font-mono text-xs">`text`</td>
              <td><code class="bg-base-300 rounded px-1">text</code></td>
            </tr>
            <tr>
              <td>Quote</td>
              <td class="font-mono text-xs">> text</td>
              <td class="prose text-xs"><blockquote>test</blockquote></td>
            </tr>
            <tr>
              <td>Image</td>
              <td class="font-mono text-xs">![](url)</td>
              <td><Icon icon="mdi:image" class="opacity-50" /></td>
            </tr>
          </tbody>
        </table>
        <a
          class="btn btn-link w-full justify-center"
          href="https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#styling-text"
          >View Guide On Github</a
        >
      </div>

      <div class="bg-base-200/50 p-3 rounded-lg text-sm">
        <p class="font-bold mb-1 flex items-center gap-1">
          <Icon icon="mdi:eye-off" /> How to hide spoilers:
        </p>
        <p class="text-xs opacity-70 mb-2">
          Use HTML tags to create a collapsible section.
        </p>
        <div class="mockup-code bg-base-300 text-base-content p-2 min-w-0">
          <pre class="text-xs"><code
              >&lt;details&gt;
  &lt;summary&gt;Spoiler Warning&lt;/summary&gt;
  The ending of the story is...
  &lt;/details&gt;</code
            ></pre>
        </div>
        <p class="text-xs mt-2 opacity-50">Output:</p>
        <details
          class="cursor-pointer border border-base-content/10 rounded px-2 py-1 mt-1 bg-base-100"
        >
          <summary class="text-xs font-bold text-error">Spoiler Warning</summary
          >
          <span class="text-xs">The ending of the story is...</span>
        </details>
      </div>
    </div>
  </div>
  <form method="dialog" class="modal-backdrop"><button>close</button></form>
</dialog>

{#snippet lotmBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="game-icons:crystal-ball" class="text-sky-400 size-5" />
        Looking for a change of pace? Read Lord of the Mysteries!
      </p>
      <p class="text-sm opacity-70 mt-1">
        Experience the journey of Klein Moretti on our beautifully formatted
        sister site: <b>beyonder.pages.dev</b>.
      </p>
    </div>
    <a
      href="https://beyonder.pages.dev"
      target="_blank"
      rel="noopener noreferrer"
      class="btn btn-sm bg-sky-600 hover:bg-sky-700 text-white border-0 min-w-30"
    >
      Read LOTM
    </a>
  </div>
{/snippet}

{#snippet ratioytBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left min-w-0 flex-1">
      <div
        class="flex flex-wrap items-center justify-center md:justify-start gap-2"
      >
        <span
          class="inline-flex items-center px-2 py-0.5 rounded-full bg-red-500/15 text-red-500 border border-red-500/35 text-[11px] font-bold uppercase tracking-wide"
        >
          by Bittu
        </span>
        <p class="text-base font-bold">
          Tired of YouTube clickbait? Try RatioYT!
        </p>
      </div>
      <p class="text-sm opacity-70 mt-1">
        See like/dislike ratios directly on video cards and filter out low-rated
        videos.
      </p>
    </div>

    <div class="flex items-center gap-3.5 shrink-0">
      <a
        href={ratioytUrl}
        target="_blank"
        rel="noopener noreferrer"
        class="btn btn-sm bg-red-600 hover:bg-red-700 text-white border-0 uppercase font-bold whitespace-nowrap"
      >
        Get RatioYT
      </a>
      <a
        href="https://ratioyt.bittu.dev/"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="RatioYT Website"
        class="shrink-0 hover:opacity-85 transition-opacity"
      >
        <img
          src="https://ratioyt.bittu.dev/logo.png"
          alt="RatioYT logo"
          loading="lazy"
          decoding="async"
          class="w-12 h-12 object-contain"
        />
      </a>
    </div>
  </div>
{/snippet}
