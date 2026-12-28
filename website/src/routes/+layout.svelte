<script lang="ts">
  import { page } from "$app/state";
  import { SITE_ORIGIN } from "$lib/site";

  let { children } = $props();
</script>

<svelte:head>
  {#if page.status < 400}
    <link rel="canonical" href="{SITE_ORIGIN}{page.url.pathname}" />
  {/if}
</svelte:head>

{@render children()}
