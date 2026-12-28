<script lang="ts">
  // Drop-in replacement for the old @iconify/svelte <Icon icon="set:name" />.
  // Icons come from one sprite file (static/icons/sprite.svg, built by
  // scripts/build-icon-sprite.mjs), so there is no runtime request to
  // api.iconify.design and no icon markup repeated in the page HTML.
  import { ICON_NAMES } from "./registry";

  let {
    icon,
    ...rest
  }: { icon: string; class?: string; [key: string]: unknown } = $props();

  const symbolId = $derived(icon.replace(":", "--"));

  $effect(() => {
    if (import.meta.env.DEV && !ICON_NAMES.includes(icon)) {
      console.warn(`[Icon] "${icon}" is not in src/lib/icons/registry.ts`);
    }
  });
</script>

<svg width="1em" height="1em" fill="currentColor" aria-hidden="true" {...rest}>
  <use href="/icons/sprite.svg#{symbolId}" />
</svg>
