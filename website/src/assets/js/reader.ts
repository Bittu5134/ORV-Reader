// Chapter reader. Everything here is progressive enhancement: the page reads fine without JS.
// Settings are applied before paint by boot.js (inlined in <head>); this module wires the UI.
import { onFirstOpen, setupDialogs } from "./lib/dialog";
import { filterList } from "./lib/filter";
import { progress, read, write } from "./lib/store";
import { bindForm, GISCUS_THEME, load } from "./settings";

type Choice = { id: string; label: string; url: string; active: boolean; auto?: boolean };
type VariantLink = { id: string; label: string; toc: string; base: string };
type ReaderData = {
  book: string; slug: string; variant: string; kind: "auto" | "tl"; tl: string; tlName: string; toc: string;
  url: string; title: string; choices: Choice[]; discussion: number | null; variants: VariantLink[];
};

const $ = <T extends Element = HTMLElement>(sel: string, root: ParentNode = document) => root.querySelector<T>(sel);
const data: ReaderData = JSON.parse($("#reader-data")!.textContent || "{}");
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

setupDialogs();

// ------------------------------------------------------------------ settings
let settings = load();
const form = $<HTMLFormElement>("[data-settings]");
if (form) {
  bindForm(form, (s) => {
    settings = s;
    wakeLock(s.wake);
    giscusTheme();
  });
}

// ------------------------------------------------------------------ screen wake lock (on by default, as before)
let lock: WakeLockSentinel | null = null;
async function wakeLock(on: boolean) {
  if (!("wakeLock" in navigator)) return;
  try {
    if (on && !lock && document.visibilityState === "visible") {
      lock = await navigator.wakeLock.request("screen");
      lock.addEventListener("release", () => (lock = null));
    } else if (!on && lock) {
      await lock.release();
    }
  } catch {
    /* denied (battery saver, iframe, …) */
  }
}
if (!("wakeLock" in navigator)) $("[data-wake-row]")?.remove();
wakeLock(settings.wake);
document.addEventListener("visibilitychange", () => settings.wake && wakeLock(true));

// ------------------------------------------------------------------ progress line, last read, scroll position
const bar = $(".progress");
const supportsTimeline = CSS.supports("animation-timeline: scroll()") && !matchMedia("(prefers-reduced-motion: reduce)").matches;
type Pos = Record<string, number>;
progress.set({ book: data.book, slug: data.slug, url: data.url, title: `Ch ${data.slug}: ${data.title}`, at: Date.now() });

const saved = read<Pos>("pos", {})[data.url];
if (saved && !location.hash && saved > 0.01 && saved < 0.99) {
  requestAnimationFrame(() => scrollTo({ top: saved * (document.documentElement.scrollHeight - innerHeight), behavior: "instant" }));
}
let posTimer = 0;
addEventListener(
  "scroll",
  () => {
    const max = document.documentElement.scrollHeight - innerHeight;
    if (!supportsTimeline && bar) bar.style.setProperty("--p", String(max > 0 ? scrollY / max : 0));
    clearTimeout(posTimer);
    posTimer = window.setTimeout(() => {
      const all = read<Pos>("pos", {});
      delete all[data.url];
      const kept = Object.entries(all).slice(-99); // the 100 most recent chapters
      write("pos", Object.fromEntries([...kept, [data.url, max > 0 ? +(scrollY / max).toFixed(4) : 0]]));
    }, 400);
  },
  { passive: true },
);

// ------------------------------------------------------------------ fullscreen, print
function toggleFullscreen() {
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  else {
    for (const d of document.querySelectorAll<HTMLDialogElement>("dialog[open]")) d.close();
    document.documentElement.requestFullscreen?.().catch(() => {});
  }
}
for (const b of document.querySelectorAll("[data-fullscreen]")) {
  if (!document.fullscreenEnabled) b.remove();
  else b.addEventListener("click", toggleFullscreen);
}
$("[data-print]")?.addEventListener("click", () => {
  $<HTMLDialogElement>("#download-dialog")?.close();
  print();
});

// ------------------------------------------------------------------ keyboard (same keys as LOTM-Reader)
const open = (id: string) => {
  const d = $<HTMLDialogElement>(`#${id}`);
  if (!d) return;
  if (d.open) d.close();
  else {
    for (const o of document.querySelectorAll<HTMLDialogElement>("dialog[open]")) o.close();
    d.showModal();
  }
};
addEventListener("keydown", (e) => {
  if (e.defaultPrevented || e.isComposing || e.repeat || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
  if ((e.target as HTMLElement).closest("input, select, textarea, [contenteditable]")) return;
  const dialogOpen = !!$("dialog[open]");
  const go = (dir: "prev" | "next") => $<HTMLAnchorElement>(`a[data-nav="${dir}"]`)?.click();
  switch (e.key.toLowerCase()) {
    case "arrowright": case "n": if (dialogOpen) return; go("next"); break;
    case "arrowleft": case "p": if (dialogOpen) return; go("prev"); break;
    case "t": open("toc-dialog"); break;
    case "s": open("settings-dialog"); break;
    case "e": open("edit-dialog"); break;
    case "f": if (dialogOpen) return; toggleFullscreen(); break;
    case "h": if (dialogOpen) return; $<HTMLAnchorElement>('a[data-key="h"]')?.click(); break;
    case "c": if (dialogOpen || !settings.comments) return; openComments(true); break;
    default: return;
  }
  e.preventDefault();
});

// ------------------------------------------------------------------ translation preference
type TlPref = Record<string, string>;
for (const a of document.querySelectorAll<HTMLAnchorElement>("[data-tl-choice]")) {
  a.addEventListener("click", () => write("tl", { ...read<TlPref>("tl", {}), [data.book]: a.dataset.tlChoice! }));
}
const pref = read<TlPref>("tl", {})[data.book];
const prefBanner = $("[data-pref-banner]");
if (prefBanner && pref && data.kind === "auto" && pref !== data.variant && !pref.startsWith("auto")) {
  const choice = data.choices.find((c) => c.id === pref);
  const name = esc(choice?.label || pref);
  if (choice && pref !== data.tl) {
    prefBanner.innerHTML = `<span>You usually read <b>${name}</b>.</span><a href="${esc(choice.url)}">Switch to ${name}</a>`;
    prefBanner.hidden = false;
  } else if (!choice) {
    prefBanner.innerHTML = `<span>This chapter isn't in <b>${name}</b> yet. Showing <b>${esc(data.tlName)}</b>.</span>`;
    prefBanner.hidden = false;
  }
}

// ------------------------------------------------------------------ contents (loaded on first open, per translation)
const tocDialog = $<HTMLDialogElement>("#toc-dialog");
if (tocDialog) {
  const body = $("[data-toc-body]", tocDialog)!;
  const input = $<HTMLInputElement>("[data-toc-filter]", tocDialog);
  const select = $<HTMLSelectElement>("[data-toc-variant]", tocDialog);
  let list: HTMLElement | null = null;
  async function render(v: VariantLink) {
    try {
      const items: [string, string, string][] = await (await fetch(v.toc)).json();
      let html = "";
      let sec: string | null = null;
      for (const [slug, title, section] of items) {
        if (section !== sec) {
          if (sec !== null) html += "</ol>";
          html += `<p class="toc-sec">${esc(section || "Chapters")}</p><ol class="toc-list">`;
          sec = section;
        }
        const cur = slug === data.slug ? ' aria-current="page"' : "";
        html += `<li data-q="${esc(slug)} ${esc(title.toLowerCase())}"><a href="${esc(v.base)}ch_${esc(slug)}"${cur}><span class="num">#${esc(slug)}</span><span>${esc(title)}</span></a></li>`;
      }
      list = document.createElement("div");
      list.innerHTML = `${html}</ol><p class="p-6 text-center text-sm text-[var(--muted)]" data-empty hidden>No chapter found.</p>`;
      body.replaceChildren(list);
      if (input?.value) filterList(list, input.value);
      else body.querySelector('[aria-current="page"]')?.scrollIntoView({ block: "center" });
    } catch {
      body.innerHTML = `<p class="p-6 text-center text-sm">Couldn't load the chapter list. <a class="underline" href="${esc(v.base.replace(/read\/$/, "").replace(/read\/([^/]+)\/$/, "$1/"))}">Open it</a></p>`;
    }
  }
  const variant = (id: string) => data.variants.find((v) => v.id === id) || { id: data.variant, label: "", toc: data.toc, base: data.url.slice(0, data.url.lastIndexOf("/") + 1) };
  onFirstOpen(tocDialog, () => render(variant(data.variant)));
  input?.addEventListener("input", () => list && filterList(list, input.value));
  select?.addEventListener("change", () => render(variant(select.value)));
}

// ------------------------------------------------------------------ footnotes as popovers
const notePop = document.createElement("div");
notePop.className = "fn-pop";
notePop.setAttribute("popover", "");
notePop.setAttribute("role", "note");
for (const ref of document.querySelectorAll<HTMLAnchorElement>("a.footnote-ref")) {
  if (!notePop.isConnected) document.body.append(notePop);
  ref.addEventListener("click", (e) => {
    const note = document.getElementById(ref.hash.slice(1));
    if (!note || !("showPopover" in notePop)) return;
    e.preventDefault();
    notePop.innerHTML = note.innerHTML;
    notePop.querySelector(".footnote-back")?.remove();
    notePop.showPopover();
  });
}

// ------------------------------------------------------------------ info banner (one, picked at random)
const bannerSlot = $("[data-info-banner]");
if (bannerSlot && settings.banner) import("./banner").then((m) => m.showBanner(bannerSlot, data)).catch(() => {});

// ------------------------------------------------------------------ comments (Giscus, loaded on request)
const giscus = $("[data-giscus]");
const showBtn = $<HTMLButtonElement>("[data-show-comments]");
const cBody = $("[data-comments-body]");
const hint = $("[data-c-hint]");
let commentsOpen = false;
let giscusTimer = 0;

function giscusTheme() {
  $<HTMLIFrameElement>("iframe.giscus-frame")?.contentWindow?.postMessage(
    { giscus: { setConfig: { theme: GISCUS_THEME[settings.theme] || "dark" } } },
    "https://giscus.app",
  );
}

function showHint(error: boolean) {
  if (!hint) return;
  hint.classList.toggle("is-error", error);
  $("[data-c-msg]", hint)!.innerHTML = error
    ? "<strong>GitHub rate limit reached.</strong> Sign in with GitHub to use your own quota, or open the thread directly."
    : "Comments not loading? Sign in with GitHub or open the thread directly.";
  hint.hidden = false;
}

function openComments(scroll = false) {
  if (!giscus || !cBody || !settings.comments) return;
  if (!commentsOpen) {
    commentsOpen = true;
    if (showBtn) showBtn.hidden = true;
    cBody.hidden = false;
    const login = $<HTMLAnchorElement>("[data-c-login]");
    if (login) login.href = `https://giscus.app/api/oauth/authorize?redirect_uri=${encodeURIComponent(location.href)}%23comments`;
    if (!read("giscus", { login: false }).login) showHint(false);
    // keep comments open on the next chapter
    for (const a of document.querySelectorAll<HTMLAnchorElement>("a[data-nav]")) {
      const u = new URL(a.href, location.href);
      u.searchParams.set("comments", "1");
      a.href = u.pathname + u.search;
    }
    const d = giscus.dataset;
    const s = document.createElement("script");
    s.src = "https://giscus.app/client.js";
    s.async = true;
    s.crossOrigin = "anonymous";
    const attrs: Record<string, string> = {
      "data-repo": d.repo!, "data-repo-id": d.repoId!, "data-category": d.category!, "data-category-id": d.categoryId!,
      "data-mapping": "number", "data-term": d.term!, "data-reactions-enabled": "1", "data-emit-metadata": "1",
      "data-input-position": "top", "data-theme": GISCUS_THEME[settings.theme] || "dark", "data-lang": "en", "data-loading": "lazy",
    };
    for (const [k, v] of Object.entries(attrs)) s.setAttribute(k, v);
    giscus.classList.add("giscus");
    giscus.after(s);
    giscusTimer = window.setTimeout(() => showHint(true), 12000);
  }
  if (scroll) $("#comments")?.scrollIntoView({ behavior: "smooth" });
}

if (giscus && showBtn) {
  addEventListener("message", (e) => {
    if (e.origin !== "https://giscus.app" || !e.data?.giscus) return;
    const g = e.data.giscus;
    clearTimeout(giscusTimer);
    if ("error" in g) {
      write("giscus", { login: false });
      showHint(true);
    } else if ("viewer" in g) {
      const name = g.viewer?.login;
      const loggedIn = typeof name === "string" && name !== "" && name !== "giscus[bot]";
      write("giscus", { login: loggedIn });
      if (hint && loggedIn) hint.hidden = true;
    }
  });
  showBtn.addEventListener("click", () => openComments());
  for (const a of document.querySelectorAll<HTMLAnchorElement>('a[href="#comments"]')) {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      openComments(true);
    });
  }
  const q = new URLSearchParams(location.search);
  if (read("giscus", { login: false }).login || q.has("comments") || q.has("giscus") || q.has("code") || location.hash === "#comments") {
    if (q.has("comments")) {
      q.delete("comments");
      history.replaceState(null, "", location.pathname + (q.size ? `?${q}` : "") + location.hash);
    }
    openComments(location.hash === "#comments");
  } else if (data.discussion) {
    // comment count from the public GitHub API, like the original reader
    fetch(`https://api.github.com/repos/${giscus.dataset.repo}/discussions/${data.discussion}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => {
        if (j && typeof j.comments === "number" && j.comments > 0) $("span", showBtn)!.textContent = `Show Comments (${j.comments})`;
      })
      .catch(() => {});
  }
}
