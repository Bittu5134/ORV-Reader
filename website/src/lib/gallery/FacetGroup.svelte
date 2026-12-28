<script lang="ts" module>
  export interface FacetOption {
    value: string;
    label: string;
    count: number;
    icon?: string;
    /** Shown with a lock: behind the reader's spoiler limit. */
    locked?: boolean;
  }
</script>

<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";

  interface Props {
    title: string;
    options: FacetOption[];
    /** Values currently selected in the query. */
    active: string[];
    /** Values excluded with "-" (multi groups only). */
    excluded?: string[];
    /** Several values can be on at once (tags). Otherwise one at a time, with an "All" row. */
    multi?: boolean;
    allLabel?: string;
    allCount?: number;
    /** Show this many rows until "Show all" is pressed. */
    limit?: number;
    emptyText?: string;
    onToggle: (value: string) => void;
    /** Multi groups: exclude a value instead (booru-style "−"). */
    onExclude?: (value: string) => void;
    onClear: () => void;
  }

  let {
    title,
    options,
    active,
    excluded = [],
    multi = false,
    allLabel = "All",
    allCount = 0,
    limit,
    emptyText,
    onToggle,
    onExclude,
    onClear,
  }: Props = $props();

  let expanded = $state(false);

  // Hide empty options unless they are selected, so a filter can always be turned off
  const available = $derived(
    options.filter(
      (o) => o.count > 0 || active.includes(o.value) || excluded.includes(o.value),
    ),
  );
  const shown = $derived(
    limit && !expanded ? available.slice(0, limit) : available,
  );
</script>

<section class="space-y-1">
  <div class="flex items-center justify-between px-2 pb-1">
    <h3
      class="text-[11px] font-mono uppercase tracking-[0.2em] text-base-content/75"
    >
      {title}
    </h3>
    {#if multi && active.length + excluded.length > 0}
      <button
        type="button"
        class="text-[11px] font-mono uppercase tracking-wider text-primary/80 hover:text-primary cursor-pointer"
        onclick={onClear}
      >
        Clear
      </button>
    {/if}
  </div>

  {#if !multi}
    <button
      type="button"
      aria-pressed={active.length === 0}
      onclick={onClear}
      class="w-full flex items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left text-sm transition-colors cursor-pointer {active.length ===
      0
        ? 'bg-primary/15 text-primary font-semibold'
        : 'text-base-content/75 hover:bg-white/5'}"
    >
      <span class="truncate">{allLabel}</span>
      <span class="font-mono text-xs tabular-nums opacity-85">{allCount}</span>
    </button>
  {/if}

  {#each shown as option (option.value)}
    {@const on = active.includes(option.value)}
    {@const off = excluded.includes(option.value)}
    <div class="group/row flex items-center gap-0.5">
    <button
      type="button"
      aria-pressed={on}
      onclick={() => onToggle(option.value)}
      class="min-w-0 flex-1 flex items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left text-sm transition-colors cursor-pointer {on
        ? 'bg-primary/15 text-primary font-semibold'
        : off
          ? 'bg-error/10 text-error line-through'
          : 'text-base-content/75 hover:bg-white/5'}"
    >
      <span class="flex items-center gap-2 min-w-0">
        {#if multi}
          <span
            class="size-3.5 shrink-0 rounded border inline-flex items-center justify-center {on
              ? 'border-primary bg-primary text-primary-content'
              : 'border-white/25'}"
            aria-hidden="true"
          >
            {#if on}<Icon icon="material-symbols:check-rounded" class="size-3" />{/if}
          </span>
        {:else if option.icon}
          <Icon icon={option.icon} class="size-4 shrink-0 opacity-85" />
        {/if}
        <span class="truncate">{option.label}</span>
        {#if option.locked}
          <Icon
            icon="material-symbols:lock-outline"
            class="size-3.5 shrink-0 opacity-75"
            aria-label="Past your spoiler limit"
          />
        {/if}
      </span>
      <span class="font-mono text-xs tabular-nums opacity-80">{option.count}</span>
    </button>
    {#if multi && onExclude}
      <button
        type="button"
        aria-pressed={off}
        aria-label="{off ? 'Stop excluding' : 'Exclude'} {option.label}"
        title="{off ? 'Stop excluding' : 'Exclude'} {option.label}"
        onclick={() => onExclude(option.value)}
        class="size-7 shrink-0 rounded-md inline-flex items-center justify-center transition cursor-pointer {off
          ? 'text-error bg-error/10'
          : 'text-base-content/70 hover:text-error hover:bg-error/10 opacity-100 lg:opacity-0 lg:group-hover/row:opacity-100 focus-visible:opacity-100'}"
      >
        <Icon icon="material-symbols:remove-rounded" class="size-4" />
      </button>
    {/if}
    </div>
  {/each}

  {#if available.length === 0 && emptyText}
    <p class="px-2 py-1 text-xs italic text-base-content/70">{emptyText}</p>
  {/if}

  {#if limit && available.length > limit}
    <button
      type="button"
      class="px-2 pt-1 text-xs text-primary/80 hover:text-primary cursor-pointer"
      onclick={() => (expanded = !expanded)}
    >
      {expanded ? "Show fewer" : `Show all ${available.length}`}
    </button>
  {/if}
</section>
