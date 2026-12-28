// Website pages (home, story list, book pages). Kept tiny: no work unless the element exists.
import { setupDialogs } from "./lib/dialog";
import { filterList } from "./lib/filter";
import { migrateLegacy, progress } from "./lib/store";

migrateLegacy();
setupDialogs();

// Home: "Continue: <chapter>"
const cont = document.querySelector<HTMLElement>("[data-continue]");
const latest = progress.latest();
if (cont && latest) {
  const a = cont.querySelector("a")!;
  a.href = latest.url;
  a.textContent = latest.title;
  cont.hidden = false;
}

// Book page: "Start Reading" becomes "Continue" once the reader has progress in that book
for (const btn of document.querySelectorAll<HTMLAnchorElement>("[data-resume]")) {
  const last = progress.get(btn.dataset.resume!);
  if (!last) continue;
  btn.href = last.url;
  const label = btn.querySelector("span");
  if (label) label.textContent = `Continue · Ch ${last.slug}`;
}

// Book page: chapter filter
for (const input of document.querySelectorAll<HTMLInputElement>("[data-filter]")) {
  const target = document.querySelector(input.dataset.filter!);
  if (target) input.addEventListener("input", () => filterList(target, input.value));
}

// Book page: reverse the chapter order (CSS column-reverse keeps the DOM, and so the tab order, intact)
for (const btn of document.querySelectorAll<HTMLButtonElement>("[data-sort]")) {
  const target = document.querySelector<HTMLElement>(btn.dataset.sort!);
  btn.addEventListener("click", () => {
    const on = !target?.hasAttribute("data-reversed");
    target?.toggleAttribute("data-reversed", on);
    btn.setAttribute("aria-pressed", String(on));
    btn.querySelector("svg")?.classList.toggle("rotate-180", on);
  });
}

// Donate page: copy buttons
for (const btn of document.querySelectorAll<HTMLButtonElement>("[data-copy]")) {
  btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(btn.dataset.copy!);
      btn.textContent = "Copied";
      setTimeout(() => (btn.textContent = "Copy"), 1500);
    } catch {
      /* clipboard blocked: the address is selectable text */
    }
  });
}
