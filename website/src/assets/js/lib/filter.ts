// Live filter for chapter lists: items carry data-q="<number> <lowercase title>".
// Sections marked [data-group] hide when none of their items match; an element with
// [data-empty] inside the container (or [data-empty-for="#id"] anywhere) shows when nothing does.

export function filterList(container: Element, query: string): number {
  const q = query.trim().toLowerCase();
  const num = /^\d+$/.test(q);
  let shown = 0;
  for (const li of container.querySelectorAll<HTMLElement>("[data-q]")) {
    const hay = li.dataset.q || "";
    const match = !q || (num ? hay.split(" ", 1)[0].startsWith(q) : hay.includes(q));
    li.hidden = !match;
    if (match) shown++;
  }
  for (const g of container.querySelectorAll<HTMLElement>("[data-group]")) {
    g.hidden = !!q && !g.querySelector("[data-q]:not([hidden])");
  }
  const empty =
    container.querySelector<HTMLElement>("[data-empty]") ??
    (container.id ? document.querySelector<HTMLElement>(`[data-empty-for="#${container.id}"]`) : null);
  if (empty) empty.hidden = shown > 0;
  return shown;
}
