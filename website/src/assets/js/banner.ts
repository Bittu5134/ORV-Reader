// The info banner under the chapter (one per page view). Ported from the original reader and
// LOTM-Reader's InfoBanner: same messages and weights, solid colours.
type Data = { book: string; slug: string; url: string };

const DISCORD = "https://discord.gg/CZdNvKaNNr";
const PATREON = "https://www.patreon.com/cw/LazyBittu";
const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
const ratioyt = /Firefox/i.test(navigator.userAgent)
  ? "https://addons.mozilla.org/en-US/firefox/addon/ratioyt/"
  : /Chrome/i.test(navigator.userAgent)
    ? "https://chromewebstore.google.com/detail/ratioyt/ibdoandiabkbigbpjmlgpmndndnjnjkm"
    : "https://ratioyt.bittu.dev/";

const btn = (href: string, label: string, c: string, ink = "#fff", ext = true) =>
  `<a class="solid-btn" style="--c:${c};--c-ink:${ink}" href="${href}"${ext ? ' target="_blank" rel="noopener"' : ""}>${label}</a>`;

const BANNERS: Record<string, { weight: number; mobile?: boolean; html: () => string }> = {
  ratioyt: {
    weight: 45, mobile: false,
    html: () => `<div><h2>Tired of YouTube clickbait? Try RatioYT</h2><p>See like/dislike ratios on video cards and filter out low-rated videos. Made by Bittu.</p></div>
      <div class="acts">${btn(ratioyt, "Get RatioYT", "#dc2626")}</div>`,
  },
  donate: {
    weight: 30,
    html: () => `<div><h2>This site is maintained by readers like you</h2><p>Hosting and domain costs are paid for entirely by community donations.</p></div>
      <div class="acts">${btn(PATREON, "Patreon", "#ffb74d", "#1a1a2e")}${btn("/donate", "Donate", "#ff5e1f", "#fff", false)}</div>`,
  },
  discord: {
    weight: 15,
    html: () => `<div><h2>Report issues on the Discord server</h2><p>Talk with other readers, share theories and hear about new chapters.</p></div>
      <div class="acts">${btn(DISCORD, "Join Discord", "#5865F2")}</div>`,
  },
  lotm: {
    weight: 6,
    html: () => `<div><h2>Looking for a change of pace? Read Lord of the Mysteries</h2><p>Follow Klein Moretti on our sister site.</p></div>
      <div class="acts">${btn("https://beyonder.pages.dev", "Read LOTM", "#0284c7")}</div>`,
  },
  github: {
    weight: 2,
    html: () => `<div><h2>Found a typo or a mistranslation?</h2><p>Every chapter is a text file on GitHub. Anyone can suggest a fix.</p></div>
      <div class="acts">${btn("https://github.com/Bittu5134/ORV-Reader", "Open GitHub", "#24292f")}</div>`,
  },
  keybinds: {
    weight: 2, mobile: false,
    html: () => `<div><h2>Read with the keyboard</h2><p><kbd>←</kbd> <kbd>→</kbd> change chapter, <kbd>T</kbd> contents, <kbd>S</kbd> settings, <kbd>F</kbd> fullscreen.</p></div>`,
  },
};

function pick(): string {
  const pool = Object.entries(BANNERS).filter(([, b]) => !(isMobile && b.mobile === false));
  let r = Math.random() * pool.reduce((s, [, b]) => s + b.weight, 0);
  for (const [id, b] of pool) {
    if (r < b.weight) return id;
    r -= b.weight;
  }
  return pool[0][0];
}

export function showBanner(slot: HTMLElement, _data: Data): void {
  const box = document.createElement("aside");
  box.className = "info-banner";
  box.setAttribute("aria-label", "Announcement");
  box.innerHTML = BANNERS[pick()].html();
  slot.replaceChildren(box);
  slot.hidden = false;
}
