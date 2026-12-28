<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";
  import { fade, scale as scaleIn } from "svelte/transition";
  import {
    CATEGORY_MAP,
    KIND_MAP,
    tagLabel,
    type GalleryBookId,
    type GalleryItem,
    type GalleryVolume,
  } from "./types";

  interface Props {
    bookId: GalleryBookId;
    items: GalleryItem[];
    activeIndex: number | null;
    volume: GalleryVolume | null;
    getVolumeLabel?: (item: GalleryItem) => string;
    isBlurred?: (item: GalleryItem) => boolean;
    onReveal?: (item: GalleryItem) => void;
    /** Apply a tag or artist as a gallery filter (the lightbox closes first). */
    onFilterTag?: (tag: string) => void;
    onFilterCharacter?: (slug: string) => void;
    /** Display name for a character slug. */
    characterName?: (slug: string) => string;
    onFilterArtist?: (artist: string) => void;
    onClose: () => void;
    onNavigate: (index: number) => void;
  }

  let {
    bookId,
    items,
    activeIndex,
    volume,
    getVolumeLabel,
    isBlurred,
    onReveal,
    onFilterTag,
    onFilterCharacter,
    characterName = (slug: string) => tagLabel(slug),
    onFilterArtist,
    onClose,
    onNavigate,
  }: Props = $props();

  // ---- Zoom and pan -----------------------------------------------------
  // scale 1 = fitted to the stage. Pinch (touch) and Ctrl+scroll or trackpad
  // pinch (desktop) zoom around the fingers or cursor; one finger pans while
  // zoomed; double-tap toggles zoom.
  const MIN_SCALE = 1;
  const MAX_SCALE = 5;
  const TAP_SLOP = 8; // px a pointer may drift and still count as a tap
  const DOUBLE_TAP_MS = 320;

  let stageEl: HTMLDivElement | undefined = $state();
  let scale = $state(1);
  let tx = $state(0);
  let ty = $state(0);
  let gesturing = $state(false);

  const zoomed = $derived(scale > 1.001);

  const pointers = new Map<number, { x: number; y: number }>();
  let pinchStart: { dist: number; scale: number } | null = null;
  let dragStart: { x: number; y: number; tx: number; ty: number } | null = null;
  let tapStart: { x: number; y: number; time: number } | null = null;
  let lastTap: { x: number; y: number; time: number } | null = null;
  let gestureMoved = false;
  // Set after a pan or pinch so the click that follows it does not toggle
  // zoom or close the lightbox. Cleared at the next pointer press.
  let suppressClick = false;
  let lastPointerType = "mouse";

  function resetView() {
    scale = 1;
    tx = 0;
    ty = 0;
    pointers.clear();
    pinchStart = null;
    dragStart = null;
    tapStart = null;
    gestureMoved = false;
    gesturing = false;
  }

  function clampPan() {
    if (!stageEl) return;
    const maxX = ((scale - 1) * stageEl.clientWidth) / 2;
    const maxY = ((scale - 1) * stageEl.clientHeight) / 2;
    tx = Math.min(maxX, Math.max(-maxX, tx));
    ty = Math.min(maxY, Math.max(-maxY, ty));
  }

  /** Offset of a viewport point from the stage centre. */
  function offsetFromCentre(x: number, y: number) {
    if (!stageEl) return { x: 0, y: 0 };
    const r = stageEl.getBoundingClientRect();
    return { x: x - (r.left + r.width / 2), y: y - (r.top + r.height / 2) };
  }

  /**
   * Zoom to `next`, keeping the point at offset (cx, cy) fixed under the
   * fingers or cursor.
   */
  function zoomAt(cx: number, cy: number, next: number) {
    const n = Math.min(MAX_SCALE, Math.max(MIN_SCALE, next));
    const f = n / scale;
    tx = cx - (cx - tx) * f;
    ty = cy - (cy - ty) * f;
    scale = n;
    if (n <= 1.001) {
      resetView();
    } else {
      clampPan();
    }
  }

  function toggleZoom(at?: { x: number; y: number }) {
    if (zoomed) {
      resetView();
      return;
    }
    const c = at ? offsetFromCentre(at.x, at.y) : { x: 0, y: 0 };
    zoomAt(c.x, c.y, 2.5);
  }

  function pointerDistance() {
    const [a, b] = [...pointers.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  }

  function pointerMidpoint() {
    const [a, b] = [...pointers.values()];
    return offsetFromCentre((a.x + b.x) / 2, (a.y + b.y) / 2);
  }

  function onStagePointerDown(e: PointerEvent) {
    if (currentBlurred || activeIndex === null) return;
    suppressClick = false;
    lastPointerType = e.pointerType;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    gestureMoved = false;
    if (pointers.size === 1) {
      tapStart = { x: e.clientX, y: e.clientY, time: e.timeStamp };
      dragStart = { x: e.clientX, y: e.clientY, tx, ty };
    } else if (pointers.size === 2) {
      tapStart = null;
      pinchStart = { dist: pointerDistance(), scale };
      gesturing = true;
    }
  }

  function onStagePointerMove(e: PointerEvent) {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    p.x = e.clientX;
    p.y = e.clientY;
    if (pointers.size === 2 && pinchStart) {
      gestureMoved = true;
      const m = pointerMidpoint();
      zoomAt(m.x, m.y, pinchStart.scale * (pointerDistance() / pinchStart.dist));
    } else if (pointers.size === 1 && dragStart && zoomed) {
      const dx = e.clientX - dragStart.x;
      const dy = e.clientY - dragStart.y;
      if (Math.hypot(dx, dy) > TAP_SLOP) gestureMoved = true;
      if (gestureMoved) {
        tx = dragStart.tx + dx;
        ty = dragStart.ty + dy;
        clampPan();
      }
    }
  }

  function onStagePointerUp(e: PointerEvent) {
    if (!pointers.has(e.pointerId)) return;
    const isTap =
      e.type === "pointerup" &&
      pointers.size === 1 &&
      !gestureMoved &&
      tapStart !== null &&
      e.timeStamp - tapStart.time < 300 &&
      Math.hypot(e.clientX - tapStart.x, e.clientY - tapStart.y) <= TAP_SLOP;

    pointers.delete(e.pointerId);
    if (gestureMoved || pinchStart) suppressClick = true;
    if (pointers.size < 2) pinchStart = null;
    if (pointers.size === 1) {
      // One finger left after a pinch: pan from where it is now, not from
      // where it started.
      const [p] = pointers.values();
      dragStart = { x: p.x, y: p.y, tx, ty };
      gestureMoved = true;
    }
    if (pointers.size === 0) {
      dragStart = null;
      gesturing = false;
    }

    if (isTap && lastPointerType === "touch") {
      const last = lastTap;
      if (
        last &&
        e.timeStamp - last.time < DOUBLE_TAP_MS &&
        Math.hypot(e.clientX - last.x, e.clientY - last.y) < 30
      ) {
        lastTap = null;
        suppressClick = true;
        toggleZoom({ x: e.clientX, y: e.clientY });
      } else {
        lastTap = { x: e.clientX, y: e.clientY, time: e.timeStamp };
      }
    }
  }

  function onStageWheel(e: WheelEvent) {
    if (currentBlurred || activeIndex === null) return;
    if (e.ctrlKey || e.metaKey) {
      // Ctrl+scroll is how trackpad pinch and desktop browsers report zoom.
      e.preventDefault();
      const c = offsetFromCentre(e.clientX, e.clientY);
      zoomAt(c.x, c.y, scale * Math.exp(-e.deltaY * 0.01));
    } else if (zoomed) {
      e.preventDefault();
      tx -= e.deltaX;
      ty -= e.deltaY;
      clampPan();
    }
  }

  function onStageClick(e: MouseEvent) {
    if (suppressClick) {
      suppressClick = false;
      return;
    }
    if (e.target === e.currentTarget) onClose();
  }

  function onImageClick() {
    if (suppressClick) {
      suppressClick = false;
      return;
    }
    // Touch uses double-tap instead, so one tap does not toggle zoom.
    if (lastPointerType === "touch") return;
    toggleZoom();
  }

  const currentItem = $derived(
    activeIndex !== null && activeIndex >= 0 && activeIndex < items.length
      ? items[activeIndex]
      : null,
  );

  const currentVolumeLabel = $derived(
    currentItem
      ? getVolumeLabel
        ? getVolumeLabel(currentItem)
        : (volume?.label ?? "")
      : "",
  );

  const currentBlurred = $derived(
    currentItem && isBlurred ? isBlurred(currentItem) : false,
  );

  const hasPrev = $derived(activeIndex !== null && activeIndex > 0);
  const hasNext = $derived(
    activeIndex !== null && activeIndex < items.length - 1,
  );

  $effect(() => {
    // Reset zoom whenever the displayed image changes. Neighbours are not
    // preloaded: each illustration is fetched only when it is actually shown.
    if (activeIndex === null) return;
    resetView();
  });

  $effect(() => {
    if (activeIndex === null) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  });

  function handleKeydown(e: KeyboardEvent) {
    if (activeIndex === null) return;
    if (
      e.defaultPrevented ||
      e.isComposing ||
      e.ctrlKey ||
      e.metaKey ||
      e.altKey ||
      e.shiftKey
    ) {
      return;
    }

    if (e.key === "Escape") {
      if (e.repeat) return;
      e.preventDefault();
      onClose();
    } else if (e.key === "ArrowLeft" && hasPrev) {
      if (e.repeat) return;
      e.preventDefault();
      onNavigate(activeIndex - 1);
    } else if (e.key === "ArrowRight" && hasNext) {
      if (e.repeat) return;
      e.preventDefault();
      onNavigate(activeIndex + 1);
    } else if (e.key.toLowerCase() === "z" && !currentBlurred) {
      if (e.repeat) return;
      e.preventDefault();
      toggleZoom();
    }
  }
</script>

<svelte:window onkeydown={handleKeydown} />

{#if currentItem && activeIndex !== null}
  {@const catMeta = CATEGORY_MAP[currentItem.category]}
  <div
    class="fixed inset-0 z-[100] flex flex-col bg-black/90 backdrop-blur-md"
    role="dialog"
    aria-modal="true"
    aria-label={currentBlurred
      ? "Hidden spoiler illustration"
      : currentItem.caption}
    transition:fade={{ duration: 160 }}
  >
    <!-- Top bar -->
    <div
      class="flex items-center justify-between gap-3 px-4 py-3 md:px-6 border-b border-white/10 bg-base-300/80 shrink-0"
    >
      <div class="flex items-center gap-2.5 min-w-0">
        <span
          class="badge badge-sm badge-soft {catMeta.badgeClass} gap-1 shrink-0 font-mono uppercase tracking-wider text-[11px]"
        >
          <Icon icon={catMeta.icon} class="size-3.5" />
          {catMeta.label}
        </span>
        <span
          class="badge badge-sm badge-soft {KIND_MAP[currentItem.kind].badgeClass} shrink-0 font-mono uppercase tracking-wider text-[11px]"
        >
          {KIND_MAP[currentItem.kind].label}
        </span>
        {#if currentItem.misc}
          <span
            class="badge badge-sm badge-soft badge-warning shrink-0 font-mono uppercase tracking-wider text-[11px]"
            title="Not one of the book's chapter illustrations"
          >
            Web-only
          </span>
        {/if}
        <span class="text-xs font-mono opacity-80 shrink-0">
          {currentVolumeLabel ? `${currentVolumeLabel} · ` : ""}{activeIndex +
            1} / {items.length}
        </span>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        {#if !currentBlurred}
          <a
            href={currentItem.src}
            target="_blank"
            rel="noopener noreferrer"
            class="btn btn-sm btn-ghost size-9 rounded-lg p-0"
            aria-label="Open original image"
            title="Open original image"
          >
            <Icon
              icon="material-symbols:open-in-new-rounded"
              class="size-4.5"
            />
          </a>

          <button
            type="button"
            class="btn btn-sm btn-ghost size-9 rounded-lg p-0"
            onclick={() => toggleZoom()}
            aria-label={zoomed ? "Fit image to screen" : "Zoom image"}
            title={zoomed ? "Fit to screen (Z)" : "Zoom in (Z)"}
          >
            <Icon
              icon={zoomed
                ? "material-symbols:zoom-out-rounded"
                : "material-symbols:zoom-in-rounded"}
              class="size-5"
            />
          </button>
        {/if}

        <button
          type="button"
          class="btn btn-sm btn-ghost size-9 rounded-lg p-0"
          onclick={onClose}
          aria-label="Close lightbox"
        >
          <Icon icon="material-symbols:close-rounded" class="size-5" />
        </button>
      </div>
    </div>

    <!-- Image stage -->
    <div
      bind:this={stageEl}
      class="relative flex-1 min-h-0 flex items-center justify-center p-3 md:p-6 overflow-hidden {currentBlurred
        ? ''
        : 'touch-none'}"
      onclick={onStageClick}
      onpointerdown={onStagePointerDown}
      onpointermove={onStagePointerMove}
      onpointerup={onStagePointerUp}
      onpointercancel={onStagePointerUp}
      onwheel={onStageWheel}
      role="presentation"
    >
      {#if hasPrev}
        <button
          type="button"
          class="fixed left-3 md:left-6 top-1/2 -translate-y-1/2 z-10 btn btn-circle size-10 bg-base-300/80 border border-white/15 hover:bg-base-300 shadow-xl"
          onclick={() => onNavigate(activeIndex - 1)}
          aria-label="Previous illustration"
        >
          <Icon icon="material-symbols:chevron-left-rounded" class="size-6" />
        </button>
      {/if}

      {#key currentItem.id}
        {#if currentBlurred}
          <div
            class="relative w-[min(90vw,40rem)] max-w-full max-h-[calc(100dvh-11rem)] flex items-center justify-center rounded-xl overflow-hidden border border-white/10 shadow-2xl bg-base-300/80"
            style={currentItem.width && currentItem.height
              ? `aspect-ratio: ${currentItem.width} / ${currentItem.height};`
              : "aspect-ratio: 3 / 4;"}
            in:scaleIn={{ start: 0.97, duration: 160 }}
          >
            <!-- Spoiler: the artwork is never requested until revealed -->
            <div
              class="absolute inset-0 bg-base-300/80"
              aria-label="Hidden spoiler illustration"
              role="img"
            ></div>
            <div
              class="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center bg-black/40 backdrop-blur-xs"
            >
              <div
                class="p-3 rounded-full bg-base-300/85 border border-white/15 text-primary shadow-lg"
              >
                <Icon
                  icon="material-symbols:visibility-off-outline-rounded"
                  class="size-6"
                />
              </div>
              <p
                class="text-sm font-mono uppercase tracking-widest font-bold text-white/90"
              >
                {currentItem.spoiler
                  ? "Lore Spoiler"
                  : currentVolumeLabel
                    ? `${currentVolumeLabel} Spoiler`
                    : "Spoiler"}
              </p>
              <button
                type="button"
                class="btn btn-sm btn-primary gap-1.5"
                onclick={() => onReveal?.(currentItem)}
              >
                <Icon
                  icon="material-symbols:visibility-outline-rounded"
                  class="size-4"
                />
                Reveal Illustration
              </button>
            </div>
          </div>
        {:else}
          <button
            type="button"
            class="p-0 m-0 border-0 bg-transparent flex items-center justify-center focus-visible:outline-2 focus-visible:outline-primary rounded-xl {zoomed
              ? 'cursor-zoom-out'
              : 'max-h-full max-w-full cursor-zoom-in'}"
            onclick={onImageClick}
            aria-label={zoomed ? "Fit image to screen" : "Zoom image"}
            title="Pinch, double-tap or Ctrl+scroll to zoom"
          >
            <img
              src={currentItem.src}
              alt={currentItem.caption}
              width={currentItem.width || undefined}
              height={currentItem.height || undefined}
              loading="lazy"
              decoding="async"
              draggable="false"
              style="transform: translate({tx}px, {ty}px) scale({scale});"
              class="rounded-xl shadow-2xl border border-white/10 select-none pointer-events-none max-h-[calc(100dvh-11rem)] max-w-full object-contain {gesturing
                ? ''
                : 'transition-transform duration-200'}"
              in:scaleIn={{ start: 0.97, duration: 160 }}
            />
          </button>
        {/if}
      {/key}

      {#if hasNext}
        <button
          type="button"
          class="fixed right-3 md:right-6 top-1/2 -translate-y-1/2 z-10 btn btn-circle size-10 bg-base-300/80 border border-white/15 hover:bg-base-300 shadow-xl"
          onclick={() => onNavigate(activeIndex + 1)}
          aria-label="Next illustration"
        >
          <Icon icon="material-symbols:chevron-right-rounded" class="size-6" />
        </button>
      {/if}
    </div>

    <!-- Footer caption & chapter link -->
    <div
      class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 py-3.5 md:px-6 border-t border-white/10 bg-base-300/75 shrink-0"
    >
      <div class="min-w-0">
        <p
          class="text-base md:text-lg font-semibold leading-snug {currentBlurred
            ? 'blur-xs select-none opacity-70'
            : 'text-base-content'}"
        >
          {currentBlurred
            ? "Spoiler caption hidden until revealed"
            : currentItem.caption}
        </p>
        {#if currentItem.chapterSlug > 0 && !currentBlurred}
          <p class="text-xs font-mono opacity-80 mt-0.5">
            Chapter {currentItem.chapterSlug}{currentItem.chapterTitle
              ? ` · ${currentItem.chapterTitle}`
              : ""}
          </p>
        {/if}

        {#if !currentBlurred}
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1.5 mt-2 text-xs">
            <span class="opacity-80">Artist:</span>
            {#if currentItem.artist}
              <button
                type="button"
                class="link link-hover font-semibold text-primary/90"
                onclick={() => {
                  onFilterArtist?.(currentItem.artist);
                  onClose();
                }}
                title="Show all works by this artist"
              >
                {currentItem.artist}
              </button>
            {:else}
              <span class="italic opacity-75">Artist unknown</span>
            {/if}
            {#if currentItem.source}
              <a
                href={currentItem.source}
                target="_blank"
                rel="noopener noreferrer"
                class="link link-hover inline-flex items-center gap-1 text-primary/80"
              >
                <Icon icon="material-symbols:link-rounded" class="size-3.5" />
                Source
              </a>
            {/if}
          </div>

          {#if currentItem.tags.length > 0 || currentItem.characters.length > 0}
            <div class="flex flex-wrap items-center gap-1.5 mt-2">
              {#each currentItem.characters as slug (slug)}
                <button
                  type="button"
                  class="badge badge-sm h-5 px-2 text-xs border-white/20 bg-white/10 hover:border-primary/60 hover:text-primary cursor-pointer"
                  onclick={() => {
                    onFilterCharacter?.(slug);
                    onClose();
                  }}
                  title="Show all works with {characterName(slug)}"
                >
                  {characterName(slug)}
                </button>
              {/each}
              {#each currentItem.tags as tag (tag)}
                <button
                  type="button"
                  class="badge badge-sm badge-outline h-5 px-2 text-xs border-white/20 hover:border-primary/60 hover:text-primary cursor-pointer"
                  onclick={() => {
                    onFilterTag?.(tag);
                    onClose();
                  }}
                  title="Show all works tagged {tagLabel(tag)}"
                >
                  #{tagLabel(tag)}
                </button>
              {/each}
            </div>
          {/if}
        {/if}
      </div>

      <div class="flex items-center gap-3 shrink-0">
        <span
          class="hidden md:inline-flex items-center gap-1.5 text-xs font-mono opacity-70"
        >
          <kbd class="kbd kbd-xs">←</kbd><kbd class="kbd kbd-xs">→</kbd>
          <kbd class="kbd kbd-xs">Z</kbd> Zoom
          <kbd class="kbd kbd-xs">Esc</kbd>
        </span>
        {#if currentItem.chapterSlug > 0 && !currentBlurred}
          <a
            href="/read/{bookId}/webnovel/{currentItem.chapterSlug}"
            class="btn btn-sm h-9 px-3.5 rounded-lg btn-primary btn-soft shrink-0 gap-1.5 text-xs font-bold"
          >
            <Icon
              icon="material-symbols:menu-book-outline-rounded"
              class="size-4"
            />
            Read Chapter {currentItem.chapterSlug}
          </a>
        {/if}
      </div>
    </div>
  </div>
{/if}
