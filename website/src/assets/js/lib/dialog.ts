// Native <dialog> + invoker commands (command / commandfor), with tiny fallbacks for
// browsers that lack invoker commands or <dialog closedby>.

export function setupDialogs(root: ParentNode = document): void {
  // Invoker commands: Baseline 2025-12. Fallback: a delegated click handler (no polyfill download).
  if (!("commandForElement" in HTMLButtonElement.prototype)) {
    root.addEventListener("click", (e) => {
      const btn = (e.target as Element).closest<HTMLButtonElement>("button[commandfor]");
      if (!btn) return;
      const target = document.getElementById(btn.getAttribute("commandfor") || "");
      if (!(target instanceof HTMLDialogElement)) return;
      const cmd = btn.getAttribute("command");
      if (cmd === "show-modal" && !target.open) target.showModal();
      else if (cmd === "close") target.close();
      else if (cmd === "request-close") target.requestClose?.() ?? target.close();
    });
  }

  // Light dismiss: closedby="any" is not in Safari yet. Require press + release outside.
  if (!("closedBy" in HTMLDialogElement.prototype)) {
    const outside = (e: PointerEvent, d: HTMLDialogElement) => {
      const r = d.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    for (const d of root.querySelectorAll<HTMLDialogElement>('dialog[closedby="any"]')) {
      let downOutside = false;
      d.addEventListener("pointerdown", (e) => (downOutside = outside(e, d)));
      d.addEventListener("pointerup", (e) => {
        if (downOutside && outside(e, d)) d.close();
      });
    }
  }
}

/** Fires `fn` once, the first time the dialog opens. */
export function onFirstOpen(d: HTMLDialogElement, fn: () => void): void {
  let done = false;
  const run = () => {
    if (done || !d.open) return;
    done = true;
    fn();
  };
  new MutationObserver(run).observe(d, { attributes: true, attributeFilter: ["open"] });
}
