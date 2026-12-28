<script lang="ts">
  import imgBG from "$lib/assets/background-stars.jpg?enhanced";
  import Icon from "$lib/icons/Icon.svelte";
  import "../../app.css";
  import { page } from "$app/state";
  import { goto } from "$app/navigation";
  import imgMeta from "$lib/assets/og.jpeg?url";
  import { SITE_ORIGIN } from "$lib/site";

  let { children } = $props();

  let isHomePage = $derived(page.url.pathname === "/");

  const description =
    "There are three ways to survive in a ruined world. Read Omniscient Reader's Viewpoint, its sequel and the one-shot stories online, or download them as EPUBs.";

  function handleBack() {
    if (typeof window !== "undefined" && window.history.length > 1) {
      goto("../");
    } else {
      goto("/");
    }
  }
  // Website pages always use the dark theme; the reader has its own setting.
  $effect(() => {
    const _ = page.url.href;
    document.documentElement.setAttribute("data-theme", "dark");
  });
</script>

<svelte:head>
  <title>ORV-Reader</title>
  <meta name="description" content={description} />

  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="ORV-Reader" />
  <meta property="og:title" content="ORV-Reader" />
  <meta property="og:description" content={description} />
  <meta property="og:image" content="{SITE_ORIGIN}{imgMeta}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="ORV-Reader" />
  <meta name="twitter:description" content={description} />
  <meta name="twitter:image" content="{SITE_ORIGIN}{imgMeta}" />
</svelte:head>

<div class="fixed inset-0 -z-10 overflow-hidden bg-black">
  <enhanced:img
    src={imgBG}
    alt=""
    sizes="100vw"
    class="w-full h-full object-cover"
    fetchpriority="high"
  />

  <!-- Darken the starfield towards the bottom so text stays readable -->
  <div
    class="absolute inset-0 bg-gradient-to-b from-black/30 to-black/70"
  ></div>
</div>

<div class="site-ui">
  {#if !isHomePage}
    <div class="fixed top-4 left-4 z-50">
      <button
        onclick={handleBack}
        class="btn btn-circle btn-ghost bg-black/50 border border-white/30 backdrop-blur-md hover:bg-white/10 transition-all shadow-lg"
        aria-label="Go back"
      >
        <Icon icon="material-symbols:arrow-back-rounded" class="size-6" />
      </button>
    </div>
  {/if}

  {@render children()}
</div>
