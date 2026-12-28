// Gallery: filters + lightbox with wheel / pinch / double-tap zoom and drag to pan.
const grid = document.querySelector<HTMLElement>("[data-gallery]")!;
const form = document.querySelector<HTMLFormElement>("[data-gallery-filters]")!;
const count = document.querySelector<HTMLElement>("[data-count]");
const figures = [...grid.querySelectorAll<HTMLElement>("figure")];

// ------------------------------------------------------------------ filters (state kept in the URL)
function applyFilters() {
  const f = new FormData(form);
  const book = String(f.get("book") || "");
  const kind = String(f.get("kind") || "");
  const ch = String(f.get("character") || "");
  let shown = 0;
  for (const fig of figures) {
    const ok =
      (!book || fig.dataset.book === book) &&
      (!kind || fig.dataset.kind === kind) &&
      (!ch || (fig.dataset.chars || "").split(" ").includes(ch));
    fig.hidden = !ok;
    if (ok) shown++;
  }
  if (count) count.textContent = String(shown);
  const params = new URLSearchParams();
  for (const [k, v] of [["book", book], ["kind", kind], ["character", ch]]) if (v) params.set(k, v);
  history.replaceState(null, "", params.size ? `?${params}` : location.pathname);
}
const initial = new URLSearchParams(location.search);
for (const [k, v] of initial) {
  const el = form.elements.namedItem(k);
  if (el instanceof RadioNodeList) el.value = v;
  else if (el instanceof HTMLSelectElement) el.value = v;
}
form.addEventListener("input", applyFilters);
if (initial.size) applyFilters();

// ------------------------------------------------------------------ lightbox
const box = document.querySelector<HTMLDialogElement>("[data-lightbox]")!;
const stage = box.querySelector<HTMLElement>("[data-lb-stage]")!;
const img = box.querySelector<HTMLImageElement>("[data-lb-img]")!;
const meta = box.querySelector<HTMLElement>("[data-lb-meta]")!;
const caption = box.querySelector<HTMLElement>("[data-lb-caption]")!;
const chapterLink = box.querySelector<HTMLAnchorElement>("[data-lb-chapter]")!;
const fullLink = box.querySelector<HTMLAnchorElement>("[data-lb-full]")!;
let current: HTMLElement | null = null;

// zoom state
let scale = 1, x = 0, y = 0;
const render = () => (img.style.transform = `translate(${x}px, ${y}px) scale(${scale})`);
function resetZoom() {
  scale = 1; x = 0; y = 0;
  img.style.transformOrigin = "0 0";
  img.style.transform = "";
}
function zoomAt(cx: number, cy: number, next: number) {
  next = Math.min(6, Math.max(1, next));
  const r = img.getBoundingClientRect();
  // keep the point under the cursor fixed
  const px = (cx - r.left) / scale, py = (cy - r.top) / scale;
  x += (scale - next) * px;
  y += (scale - next) * py;
  scale = next;
  if (scale === 1) { x = 0; y = 0; }
  render();
}

function show(fig: HTMLElement) {
  current = fig;
  resetZoom();
  const d = fig.dataset;
  const thumb = fig.querySelector("img")!;
  img.src = thumb.currentSrc || thumb.src; // instant low-res, then the full image
  img.width = Number(d.w);
  img.height = Number(d.h);
  const full = new Image();
  full.decoding = "async";
  full.src = d.src!;
  full.decode().then(() => current === fig && (img.src = d.src!)).catch(() => {});
  img.alt = d.caption || "";
  meta.textContent = d.meta || "";
  caption.textContent = d.caption || "";
  fullLink.href = d.src!;
  chapterLink.hidden = !d.url;
  if (d.url) chapterLink.href = d.url;
}

function step(dir: 1 | -1) {
  const visible = figures.filter((f) => !f.hidden);
  if (!current || !visible.length) return;
  const i = visible.indexOf(current);
  show(visible[(i + dir + visible.length) % visible.length]);
}

grid.addEventListener("click", (e) => {
  const fig = (e.target as Element).closest<HTMLElement>("figure");
  if (!fig) return;
  show(fig);
  box.showModal();
});
box.querySelector("[data-lb-prev]")!.addEventListener("click", () => step(-1));
box.querySelector("[data-lb-next]")!.addEventListener("click", () => step(1));
box.addEventListener("keydown", (e) => {
  if (e.key === "ArrowLeft") step(-1);
  else if (e.key === "ArrowRight") step(1);
});
box.addEventListener("close", () => {
  current?.querySelector("button")?.focus();
  img.removeAttribute("src");
});

stage.addEventListener("wheel", (e) => {
  e.preventDefault();
  zoomAt(e.clientX, e.clientY, scale * (e.deltaY < 0 ? 1.2 : 1 / 1.2));
}, { passive: false });

// pointers: one finger/mouse pans when zoomed (or swipes when not), two fingers pinch
const pts = new Map<number, { x: number; y: number }>();
let pinchDist = 0, lastTap = 0, swipeX = 0;
stage.addEventListener("pointerdown", (e) => {
  stage.setPointerCapture(e.pointerId);
  pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pts.size === 2) {
    const [a, b] = [...pts.values()];
    pinchDist = Math.hypot(a.x - b.x, a.y - b.y);
  } else {
    swipeX = e.clientX;
    const now = Date.now();
    if (now - lastTap < 300) zoomAt(e.clientX, e.clientY, scale > 1 ? 1 : 2.5);
    lastTap = now;
  }
});
stage.addEventListener("pointermove", (e) => {
  const prev = pts.get(e.pointerId);
  if (!prev) return;
  pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pts.size === 2) {
    const [a, b] = [...pts.values()];
    const d = Math.hypot(a.x - b.x, a.y - b.y);
    if (pinchDist) zoomAt((a.x + b.x) / 2, (a.y + b.y) / 2, scale * (d / pinchDist));
    pinchDist = d;
  } else if (scale > 1) {
    x += e.clientX - prev.x;
    y += e.clientY - prev.y;
    render();
  }
});
const end = (e: PointerEvent) => {
  pts.delete(e.pointerId);
  if (pts.size < 2) pinchDist = 0;
  if (!pts.size && scale === 1) {
    const dx = e.clientX - swipeX;
    if (Math.abs(dx) > 60) step(dx < 0 ? 1 : -1);
  }
};
stage.addEventListener("pointerup", end);
stage.addEventListener("pointercancel", end);
