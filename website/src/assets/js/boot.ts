// Inlined into the reader's <head> (partials/reader-boot.njk): apply saved settings before first paint.
import { migrateLegacy } from "./lib/store";
import { apply, load } from "./settings";

try {
  migrateLegacy();
  apply(load());
} catch {
  /* storage blocked: defaults from the stylesheet apply */
}
