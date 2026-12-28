<script lang="ts">
  import "../../app.css";
  import { onMount, onDestroy, tick } from "svelte";
  import { browser } from "$app/environment";
  import { page } from "$app/state";
  import { goto, afterNavigate } from "$app/navigation";
  import "./reader.css";
  import Icon from "$lib/icons/Icon.svelte";

  // Components
  import Navbar from "$lib/reader/Navbar.svelte";
  import InfoBanner from "$lib/reader/InfoBanner.svelte";
  import {
    applyRichText,
    defaultSettings,
    giscusTheme,
    loadSettings,
  } from "$lib/reader/settings";
  import logo from "$lib/assets/od-stigma.webp?enhanced";

  let { children } = $props();

  // --- Logic: User Preferences ---
  // Defaults, themes and rich-text styles live in $lib/reader/settings.ts.
  class UserPreferences {
    config = $state(defaultSettings());

    constructor() {
      if (browser) {
        this.load();
        $effect(() => {
          localStorage.setItem("readerSettings", JSON.stringify(this.config));
          document.documentElement.setAttribute(
            "data-theme",
            this.config.theme,
          );
          applyRichText(this.config, document.documentElement);
        });
      }
    }

    load() {
      this.config = loadSettings(localStorage.getItem("readerSettings"));
      document.documentElement.setAttribute("data-theme", this.config.theme);
    }

    reset() {
      if (confirm("Reset settings?")) {
        this.config = defaultSettings();
      }
    }
  }

  // --- State ---
  const prefs = new UserPreferences();
  let mainContainer: HTMLDivElement;
  let navbarRef: any;
  let scrollProgress = $state(0);

  // --- Giscus Lazy Loading & Error Mitigation State ---
  let giscusLoggedIn = $state<boolean>(
    browser ? localStorage.getItem("giscusLoggedIn") === "true" : false,
  );
  let commentsOpen = $state<boolean>(false);
  let commentCount = $state<number | null>(null);
  let giscusStatus = $state<"idle" | "loading" | "success" | "error">("idle");
  let giscusTimeoutId: any = null;

  function revealComments() {
    commentsOpen = true;
    giscusStatus = "loading";
    startGiscusTimeout();
  }

  function startGiscusTimeout() {
    if (giscusTimeoutId) clearTimeout(giscusTimeoutId);
    giscusTimeoutId = setTimeout(() => {
      if (giscusStatus === "loading") {
        console.warn(`[Giscus] Timeout check for discussion ${githubID}`);
        // Only set error if still in loading state after 12s without any Giscus message
        giscusStatus = "error";
      }
    }, 12000);
  }

  async function fetchCommentCount(id: number) {
    if (!id || id <= 0) return;
    try {
      const res = await fetch(
        `https://api.github.com/repos/bittu5134/orv-reader/discussions/${id}`,
      );
      if (!res.ok) return;
      const data = await res.json();
      if (typeof data.comments === "number" && data.comments > 0) {
        commentCount = data.comments;
      } else {
        commentCount = 0;
      }
    } catch (err) {
      console.warn("[Giscus] Failed to fetch comments count:", err);
    }
  }

  // Listen for Giscus postMessages and custom events
  $effect(() => {
    if (!browser) return;

    const handleMessage = (event: MessageEvent) => {
      if (event.origin !== "https://giscus.app") return;
      const giscusData = event.data?.giscus;
      if (!giscusData) return;

      if ("error" in giscusData) {
        console.warn("[Giscus] Error reported:", giscusData.error);
        giscusStatus = "error";
        giscusLoggedIn = false;
        localStorage.setItem("giscusLoggedIn", "false");
        if (giscusTimeoutId) {
          clearTimeout(giscusTimeoutId);
          giscusTimeoutId = null;
        }
      } else {
        // Any non-error message from giscus.app (viewer, discussion, resize, etc.) confirms comments loaded
        giscusStatus = "success";
        if (giscusTimeoutId) {
          clearTimeout(giscusTimeoutId);
          giscusTimeoutId = null;
        }

        if ("viewer" in giscusData) {
          const username = giscusData.viewer?.login;
          const isLoggedIn =
            typeof username === "string" &&
            username.trim() !== "" &&
            username !== "null" &&
            username !== "undefined" &&
            username !== "giscus[bot]";

          giscusLoggedIn = isLoggedIn;
          localStorage.setItem("giscusLoggedIn", String(isLoggedIn));
        }
      }
    };

    const handleOpenComments = () => {
      if (!commentsOpen) {
        revealComments();
      }
    };

    const handleLinkClick = (e: MouseEvent) => {
      const target = (e.target as HTMLElement).closest("a");
      if (target && target.getAttribute("href") === "#comments") {
        if (!commentsOpen) {
          revealComments();
        }
      }
    };

    window.addEventListener("message", handleMessage);
    window.addEventListener("open-comments", handleOpenComments);
    window.addEventListener("click", handleLinkClick);

    return () => {
      window.removeEventListener("message", handleMessage);
      window.removeEventListener("open-comments", handleOpenComments);
      window.removeEventListener("click", handleLinkClick);
    };
  });

  // Watch for navigation/chapter changes to decide auto-open vs lazy load button
  $effect(() => {
    if (!prefs.config.showComments) return;

    const id = githubID;
    const slug = bookSlug;

    if (browser) {
      const urlParams = page.url.searchParams;
      const hasCommentsParam = urlParams.has("comments");
      const hasGiscusParam = urlParams.has("giscus");
      const hasCodeParam = urlParams.has("code");
      const isHashComments = page.url.hash === "#comments";

      const storedLogin = localStorage.getItem("giscusLoggedIn") === "true";
      giscusLoggedIn = storedLogin;

      const forceOpen =
        storedLogin ||
        hasCommentsParam ||
        hasGiscusParam ||
        hasCodeParam ||
        isHashComments;

      if (forceOpen) {
        commentsOpen = true;
        giscusStatus = "loading";

        // Remove ?comments=1 parameter immediately from address bar to keep URL clean
        if (hasCommentsParam) {
          urlParams.delete("comments");
          const newSearch = urlParams.toString();
          const newUrl =
            window.location.pathname +
            (newSearch ? "?" + newSearch : "") +
            window.location.hash;
          window.history.replaceState({}, "", newUrl);
        }

        startGiscusTimeout();
      } else {
        commentsOpen = false;
        giscusStatus = "idle";
        commentCount = null;
        fetchCommentCount(id);
      }
    }

    return () => {
      if (giscusTimeoutId) {
        clearTimeout(giscusTimeoutId);
        giscusTimeoutId = null;
      }
    };
  });

  // Chapter data comes from the route's prerendered load (read/[book]/[tl]/[slug])
  const bookSlug = $derived(page.data.book as string);
  const currentTL = $derived(page.data.tl as string);
  const chapterSlug = $derived(String(page.data.chapter.slug));
  const currentChapter = $derived(Number(page.data.chapter.slug));
  const chapterTitle = $derived(page.data.chapter.title as string);
  const githubID = $derived((page.data.chapter.discussion as number) || 1);
  const totalChapters = $derived(page.data.total as number);
  const prevSlug = $derived(page.data.prev as string | null);
  const nextSlug = $derived(page.data.next as string | null);
  const tls = $derived(
    page.data.tls as { id: string; label: string; hasChapter: boolean }[],
  );
  const bookTitle = $derived(page.data.bookTitle as string);
  const tlLabel = $derived(page.data.tlLabel as string);
  const pageTitle = $derived(
    `${chapterTitle || `Chapter ${chapterSlug}`} | ${bookTitle}`,
  );
  const pageDescription = $derived(
    `Read ${bookTitle} chapter ${chapterSlug}${chapterTitle ? `: ${chapterTitle}` : ""} online (${tlLabel}).`,
  );

  let navState = $state({ searchQuery: "", selectedTL: "fan" });

  // 4. Sync internal state with URL
  $effect(() => {
    navState.selectedTL = currentTL;
  });

  function readerPathId(url: URL): string | null {
    const p = url.pathname.replace(/\/$/, "").split("/").filter(Boolean);
    if (p[0] !== "read" || p.length < 4) return null;
    return `${p[1]}/${p[2]}/${p[3]}`;
  }

  async function scrollReaderToTop() {
    await tick();

    requestAnimationFrame(() => {
      window.scrollTo({
        top: 0,
        left: 0,
        behavior: "auto",
      });
      scrollProgress = 0;
    });
  }

  // --- Handlers ---

  afterNavigate(async ({ from, to }) => {
    const { littlefoot } = await import("littlefoot");
    littlefoot({
      activateOnHover: true,
      hoverDelay: 50,
      dismissOnUnhover: true,
      buttonTemplate: `<button aria-label="Footnote <% number %>" class="relative btn btn-xs btn-info px-3 py-2 h-3 text-sm mx-1 font-mono"><% number %></button>`,
    });

    if (!browser || !from || !to) return;

    const prevId = readerPathId(from.url);
    const nextId = readerPathId(to.url);
    // When loading a new chapter ensure reader scrolls to top of page
    if (prevId && nextId && prevId !== nextId) {
      await scrollReaderToTop();
    }
  });

  function updateScrollProgress() {
    const doc = document.documentElement;
    const maxScroll = Math.max(0, doc.scrollHeight - window.innerHeight);
    scrollProgress =
      maxScroll > 0
        ? Math.min(100, Math.max(0, (window.scrollY / maxScroll) * 100))
        : 0;
  }

  // --- Screen wake lock (the old reader kept the screen on while reading) ---
  let wakeLock: WakeLockSentinel | null = null;

  async function requestWakeLock() {
    if (!prefs.config.keepAwake || !("wakeLock" in navigator)) return;
    if (document.visibilityState !== "visible" || wakeLock) return;
    try {
      wakeLock = await navigator.wakeLock.request("screen");
      wakeLock.addEventListener("release", () => (wakeLock = null));
    } catch {
      // Not allowed (battery saver, iframe, ...): reading still works
    }
  }

  $effect(() => {
    if (!browser) return;
    if (prefs.config.keepAwake) requestWakeLock();
    else wakeLock?.release().catch(() => {});
    const onVisible = () => requestWakeLock();
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  });

  onMount(async () => {
    // Remove the pre-paint preference stylesheet from src/app.html; the inline
    // styles on the root element are authoritative from here on.
    document.getElementById("pref-boot")?.remove();
    if (browser) {
      try {
        const lastRead = JSON.parse(localStorage.getItem("lastRead") || "{}");
        // Check if saved position matches current URL
        if (lastRead.slug == currentChapter && lastRead.book === bookSlug) {
          window.scrollTo({ top: lastRead.scroll, behavior: "instant" });
        }
      } catch {
        // Ignore malformed localStorage entry
      }
      updateScrollProgress();
      window.addEventListener("scroll", handleScroll, { passive: true });
    }
  });

  onDestroy(() => {
    if (browser) {
      window.removeEventListener("scroll", handleScroll);
      wakeLock?.release().catch(() => {});
    }
  });

  function handleScroll() {
    updateScrollProgress();
    localStorage.setItem(
      "lastRead",
      JSON.stringify({
        book: bookSlug,
        tl: currentTL,
        slug: currentChapter,
        scroll: window.scrollY,
        timestamp: Date.now(),
      }),
    );
  }

  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      navbarRef?.closeAllModals?.();
      document.documentElement.requestFullscreen().catch(console.error);
    } else {
      document.exitFullscreen().catch(console.error);
    }
  }

  function isEditableTarget(target: EventTarget | null): boolean {
    if (!(target instanceof Element)) return false;
    if (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return true;
    return target instanceof HTMLElement && target.isContentEditable;
  }

  function handleKeydown(event: KeyboardEvent) {
    if (
      event.defaultPrevented ||
      event.isComposing ||
      event.repeat ||
      event.ctrlKey ||
      event.metaKey ||
      event.altKey ||
      event.shiftKey
    ) {
      return;
    }

    if (isEditableTarget(event.target)) return;

    const openDialog = document.querySelector("dialog[open]");
    const isNavbarDialog = Boolean(
      openDialog?.hasAttribute("data-navbar-modal"),
    );
    if (openDialog && !isNavbarDialog) return;

    const key = event.key.toLowerCase();

    switch (key) {
      case "t":
        event.preventDefault();
        navbarRef?.openTOC();
        break;
      case "s":
        event.preventDefault();
        navbarRef?.openSettings();
        break;
      case "e":
        event.preventDefault();
        navbarRef?.openEdit();
        break;
      case "d":
        event.preventDefault();
        navbarRef?.openDownload();
        break;
      case "h":
        if (openDialog) return;
        event.preventDefault();
        goto(`/book/${bookSlug}`);
        break;
      case "c":
        if (openDialog || !prefs.config.showComments) return;
        event.preventDefault();
        if (!commentsOpen) {
          revealComments();
        }
        document
          .getElementById("comments")
          ?.scrollIntoView({ behavior: "smooth" });
        break;
      case "f":
        if (openDialog) return;
        event.preventDefault();
        toggleFullscreen();
        break;
      case "n":
      case "arrowright":
        if (openDialog) return;
        if (nextSlug) {
          event.preventDefault();
          goto(
            `/read/${bookSlug}/${currentTL}/${nextSlug}${commentsOpen ? "?comments=1" : ""}`,
          );
        }
        break;
      case "p":
      case "arrowleft":
        if (openDialog) return;
        if (prevSlug) {
          event.preventDefault();
          goto(
            `/read/${bookSlug}/${currentTL}/${prevSlug}${commentsOpen ? "?comments=1" : ""}`,
          );
        }
        break;
    }
  }
</script>

<svelte:head>
  <title>{pageTitle}</title>
  <meta name="description" content={pageDescription} />
  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="ORV-Reader" />
  <meta property="og:title" content={pageTitle} />
  <meta property="og:description" content={pageDescription} />
  <meta name="twitter:card" content="summary" />
  <meta name="twitter:title" content={pageTitle} />
  <meta name="twitter:description" content={pageDescription} />
</svelte:head>

<svelte:window onkeydown={handleKeydown} />

<div
  bind:this={mainContainer}
  data-reader-root
  class="min-h-screen w-full bg-base-100 text-base-content relative transition-colors duration-200"
  style="
    --chapter-font: {prefs.config.font}, sans-serif;
    --chapter-size: {prefs.config.fontSize}px; 
    --chapter-weight: {prefs.config.fontWeight};
    --chapter-lh: {prefs.config.lineHeight};
    --chapter-indent: {prefs.config.indent ? '1.5em' : '0'};
    --chapter-align: {prefs.config.textAlign};
    --chapter-hyphens: {prefs.config.hyphens ? 'auto' : 'none'};
    --card-bg-opacity: {prefs.config.solidBackground ? 1 : 0};
  "
>
  <div
    class="reader-chrome fixed top-0 left-0 h-[2px] bg-primary/80 z-[60] pointer-events-none transition-[width] duration-75"
    style="width: {scrollProgress}%;"
    aria-hidden="true"
  ></div>

  <Navbar
    bind:this={navbarRef}
    {prefs}
    {bookSlug}
    {tls}
    {chapterSlug}
    {currentTL}
    bind:navState
  />

  <main class="mx-auto max-w-[800px] w-full px-4 pt-4 pb-10 md:px-8 z-0 relative">
    <div
      class="absolute inset-0 bg-base-200 -z-10 transition-opacity duration-300"
      style="opacity: var(--card-bg-opacity);"
    ></div>

    <div class="reader-chrome flex justify-center py-[2vh]" aria-hidden="true">
      <enhanced:img
        src={logo}
        alt=""
        class="h-[clamp(70px,20vh,min(200px,90vw))] w-auto"
        fetchpriority="high"
      />
    </div>

    <article
      class="chapter-content prose max-w-none wrap-break-word"
      class:hide-wordcount={!prefs.config.showWordCount}
    >
      {@render children()}
    </article>

    <div
      class="reader-chrome mt-16 flex items-center justify-between border-t border-base-content/10 pt-8"
    >
      <a
        href={!prevSlug
          ? `/book/${bookSlug}`
          : `/read/${bookSlug}/${currentTL}/${prevSlug}${commentsOpen ? "?comments=1" : ""}`}
        class="btn btn-soft btn-sm gap-2"
        aria-label={!prevSlug ? "Go Home" : "Previous Chapter"}
      >
        <Icon
          icon={!prevSlug ? "iconamoon:home-light" : "mage:previous"}
          class="size-5"
        />
        <span class="hidden sm:inline">{!prevSlug ? "Home" : "Prev"}</span>
      </a>

      <span class="text-xs font-mono font-bold opacity-50 tracking-wider text-center">
        CH. {chapterSlug}
        <span class="block font-normal normal-case tracking-normal">{tlLabel}</span>
      </span>

      <a
        href={!nextSlug
          ? `/book/${bookSlug}`
          : `/read/${bookSlug}/${currentTL}/${nextSlug}${commentsOpen ? "?comments=1" : ""}`}
        class="btn btn-soft btn-sm gap-2"
        aria-label={!nextSlug ? "Go Home" : "Next Chapter"}
        data-sveltekit-preload-data="viewport"
      >
        <span class="hidden sm:inline">{!nextSlug ? "Home" : "Next"}</span>
        <Icon
          icon={!nextSlug ? "iconamoon:home-light" : "mage:next"}
          class="size-5"
        />
      </a>
    </div>
  </main>

  {#if prefs.config.showBottomBanner}
    <InfoBanner position={page.data.position as number} total={totalChapters} />
  {/if}

  {#if prefs.config.showComments}
    <div
      id="comments"
      class="sm:mx-auto mx-0 max-w-3xl sm:px-6 px-4 pb-12 scroll-mt-20"
    >
      {#if !commentsOpen}
        <div
          id="show-discussion-container"
          class="my-6 text-center max-w-xl mx-auto px-2"
        >
          <button
            id="show-discussion-btn"
            onclick={() => revealComments()}
            class="w-full sm:w-auto min-w-[280px] min-h-[56px] py-4 px-8 btn btn-primary rounded-xl font-bold text-base md:text-lg shadow-md hover:shadow-xl hover:scale-[1.02] active:scale-[0.98] transition-all duration-200 flex items-center justify-center gap-3 mx-auto cursor-pointer"
          >
            <Icon icon="iconamoon:comment-bold" class="size-6" />
            <span>
              {commentCount !== null && commentCount > 0
                ? `Show Comments (${commentCount})`
                : "Show Comments"}
            </span>
          </button>
        </div>
      {:else}
        {#if giscusStatus === "error"}
          <div
            class="rounded-box bg-warning/5 border border-warning/30 text-base-content p-5 my-4 max-w-xl mx-auto text-center flex flex-col items-center gap-3"
          >
            <div
              class="size-10 bg-warning/15 text-warning rounded-full flex items-center justify-center"
            >
              <Icon
                icon="heroicons:exclamation-triangle-solid"
                class="size-5"
              />
            </div>
            <div class="space-y-1 max-w-md">
              <h3 class="text-sm sm:text-base font-semibold text-warning">
                GitHub Rate Limit Reached
              </h3>
              <p class="text-xs sm:text-sm opacity-75 leading-relaxed">
                Sign in with GitHub to use your personal quota, or open the
                discussion thread directly.
              </p>
            </div>
            <div class="flex flex-wrap gap-2 justify-center items-center pt-1">
              <a
                href={`https://giscus.app/api/oauth/authorize?redirect_uri=${encodeURIComponent(
                  browser ? window.location.href : "",
                )}#comments`}
                class="btn btn-warning btn-sm rounded-lg font-medium gap-1.5"
              >
                <Icon icon="material-symbols:login-rounded" class="size-4" />
                <span>Log In with GitHub</span>
              </a>
              <a
                href={`https://github.com/bittu5134/orv-reader/discussions/${githubID}`}
                target="_blank"
                rel="noopener noreferrer"
                class="btn btn-ghost btn-sm border border-warning/30 hover:bg-warning/10 rounded-lg font-medium gap-1.5"
              >
                <Icon icon="material-symbols:open-in-new" class="size-4" />
                <span>Open Thread</span>
              </a>
            </div>
          </div>
        {:else if !giscusLoggedIn}
          <div
            class="rounded-box bg-base-200/60 border border-base-content/10 text-base-content px-4 py-3 mb-5 flex flex-col sm:flex-row items-center justify-between gap-3"
          >
            <div class="flex items-center gap-2.5 text-center sm:text-left">
              <Icon
                icon="iconamoon:information-circle"
                class="size-4.5 opacity-60 shrink-0 hidden sm:block"
              />
              <p class="text-xs sm:text-sm opacity-75">
                Having trouble loading comments? Sign in or view the thread on
                GitHub.
              </p>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <a
                href={`https://giscus.app/api/oauth/authorize?redirect_uri=${encodeURIComponent(
                  browser ? window.location.href : "",
                )}#comments`}
                class="btn btn-primary btn-xs rounded-md font-medium gap-1.5 px-3 whitespace-nowrap"
              >
                <Icon icon="mdi:github" class="size-3.5" />
                <span>Sign In</span>
              </a>
              <a
                href={`https://github.com/bittu5134/orv-reader/discussions/${githubID}`}
                target="_blank"
                rel="noopener noreferrer"
                class="btn btn-ghost btn-xs border border-base-content/15 hover:border-base-content/30 rounded-md font-medium gap-1 px-3 whitespace-nowrap"
              >
                <span>GitHub</span>
                <Icon
                  icon="material-symbols:open-in-new"
                  class="size-3.5 opacity-70"
                />
              </a>
            </div>
          </div>
        {/if}

        {#if giscusStatus !== "error"}
          <div>
            {#await import("@giscus/svelte") then { default: Giscus }}
              <Giscus
                id="comments-giscus"
                repo="Bittu5134/ORV-Reader"
                repoId="R_kgDOOHNFOQ"
                category="General"
                categoryId="DIC_kwDOOHNFOc4CoREL"
                mapping="number"
                term={String(githubID)}
                reactionsEnabled="1"
                emitMetadata="1"
                inputPosition="top"
                theme={giscusTheme(prefs.config.theme)}
                lang="en"
                loading="lazy"
              />
            {/await}
          </div>
        {/if}
      {/if}
    </div>
  {/if}
</div>

<style>
  .chapter-content {
    font-family: var(--chapter-font);
    font-size: var(--chapter-size);
    line-height: var(--chapter-lh);
    text-align: var(--chapter-align);
    hyphens: var(--chapter-hyphens);
    font-weight: var(--chapter-weight, 400);
  }

  .chapter-content :global(p) {
    text-indent: var(--chapter-indent);
  }

  :global(:fullscreen) {
    width: 100vw;
    height: 100vh;
    overflow-y: auto;
    overflow-x: hidden;
    background-color: var(--fallback-b1, oklch(var(--b1) / 1));
  }
</style>
