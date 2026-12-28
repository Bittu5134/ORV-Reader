// Justified rows (Flickr / Google Photos style): every row is scaled to the
// full container width, images keep their shape, and row breaks are chosen
// together so the last row fills too instead of leaving a gap.

export interface JustifiedRow {
  start: number;
  end: number; // exclusive
  height: number;
  /** False only when there are too few images to fill the row at a sane height. */
  full: boolean;
}

const MIN_RATIO = 0.4;
const MAX_RATIO = 3;
const MAX_PER_ROW = 14;

export function clampRatio(width: number, height: number): number {
  if (!width || !height) return 0.8;
  return Math.min(MAX_RATIO, Math.max(MIN_RATIO, width / height));
}

/**
 * Splits images (given as width/height ratios) into rows.
 * Minimises how far each row's height strays from `target`, over all rows at once.
 */
export function justifyRows(
  ratios: number[],
  width: number,
  target: number,
  gap: number,
): JustifiedRow[] {
  const n = ratios.length;
  if (n === 0 || width <= 0) return [];
  const maxHeight = target * 1.6;

  // best[i]: lowest cost to lay out the first i images; from[i]: where its last row starts
  const best = new Array<number>(n + 1).fill(Infinity);
  const from = new Array<number>(n + 1).fill(0);
  best[0] = 0;

  for (let i = 1; i <= n; i++) {
    let sum = 0;
    for (let j = i - 1; j >= 0 && i - j <= MAX_PER_ROW; j--) {
      sum += ratios[j];
      const count = i - j;
      const h = (width - gap * (count - 1)) / sum;
      if (h < target * 0.45 && count > 1) break; // more images only make it shorter
      // A row that cannot reach full width is capped; penalise the gap it leaves
      const shown = Math.min(h, maxHeight);
      const fill = (sum * shown + gap * (count - 1)) / width;
      const cost = ((shown - target) / target) ** 2 + (1 - Math.min(1, fill)) * 4;
      if (best[j] + cost < best[i]) {
        best[i] = best[j] + cost;
        from[i] = j;
      }
    }
  }

  const rows: JustifiedRow[] = [];
  for (let i = n; i > 0; i = from[i]) {
    const start = from[i];
    let sum = 0;
    for (let k = start; k < i; k++) sum += ratios[k];
    const h = (width - gap * (i - start - 1)) / sum;
    rows.push({ start, end: i, height: Math.min(h, maxHeight), full: h <= maxHeight });
  }
  return rows.reverse();
}
