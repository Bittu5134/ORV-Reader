"""Subset the website's reader fonts to the characters the site actually uses.

Source fonts live in scripts/assets/fonts-src/. Subsets are written to
website/src/lib/fonts/ as WOFF2 (Vite then hashes the file names).

Character set = every distinct character in:
  - chapters/**/*.md                      (the book text)
  - website/src/**/*.{svelte,ts,html,css,json}, minus generated files
plus a small set of extra ranges (printable ASCII, Latin-1, Latin Extended-A,
general punctuation, arrows) so typing or a new chapter does not fall back
to the system font for ordinary letters and quotes.

Characters a font does not contain are skipped by pyftsubset. Those fall back
to the system font, as they already do today (for example CJK characters).

Usage (from the repo root):
    python scripts/tools/subset_fonts.py            # write subsets + report
    python scripts/tools/subset_fonts.py --check    # exit 1 if the corpus has
                                                    # characters outside the set
"""

import argparse
import glob
import os
import subprocess
import sys

from fontTools.ttLib import TTFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC_DIR = os.path.join(ROOT, "scripts", "assets", "fonts-src")
OUT_DIR = os.path.join(ROOT, "website", "src", "lib", "fonts")
CHARS_FILE = os.path.join(ROOT, "scripts", "assets", "font-chars.txt")

# Fonts the site actually loads (see @font-face in website/src/app.css).
# Roboto is intentionally not listed: it has no @font-face rule.
FONTS = [
    "Alegreya-Variable.woff2",
    "Alegreya-Italic-Variable.woff2",
    "CrimsonPro-Variable.woff2",
    "CrimsonPro-Italic-Variable.woff2",
    "EBGaramond-Variable.woff2",
    "EBGaramond-Italic-Variable.woff2",
    "Bookerly.woff",
    "Bookerly-Italic.woff",
    "Bookerly-Bold.woff",
    "Bookerly-BoldItalic.woff",
]

# Extra ranges added on top of the corpus (inclusive).
EXTRA_RANGES = [
    (0x0020, 0x007E),  # printable ASCII
    (0x00A0, 0x00FF),  # Latin-1 Supplement
    (0x0100, 0x017F),  # Latin Extended-A
    (0x2000, 0x206F),  # General Punctuation (quotes, dashes, ellipsis)
    (0x2190, 0x21FF),  # Arrows
    (0x20AC, 0x20AC),  # Euro sign
    (0x2122, 0x2122),  # Trademark
]

CORPUS_GLOBS = [
    "chapters/**/*.md",
    "website/src/**/*.svelte",
    "website/src/**/*.ts",
    "website/src/**/*.html",
    "website/src/**/*.css",
    "website/src/**/*.json",
]
EXCLUDE_PARTS = {os.path.join("website", "src", "lib", "generated")}


def corpus_chars():
    chars = set()
    for pattern in CORPUS_GLOBS:
        for path in glob.glob(os.path.join(ROOT, pattern), recursive=True):
            rel = os.path.relpath(path, ROOT)
            if any(rel.startswith(p + os.sep) for p in EXCLUDE_PARTS):
                continue
            with open(path, encoding="utf-8", errors="ignore") as f:
                chars.update(f.read())
    # Whitespace other than the plain space carries no glyph of its own.
    chars.discard("\n")
    chars.discard("\r")
    chars.discard("\t")
    return chars


def wanted_codepoints(corpus):
    cps = set()
    for ch in corpus:
        cps.add(ord(ch))
    for lo, hi in EXTRA_RANGES:
        cps.update(range(lo, hi + 1))
    return sorted(cps)


def write_chars_file(cps):
    os.makedirs(os.path.dirname(CHARS_FILE), exist_ok=True)
    with open(CHARS_FILE, "w", encoding="utf-8") as f:
        f.write("".join(chr(c) for c in cps if c > 0x20) + "\n")


def subset(src_path, out_path, cps):
    unicodes = ",".join(f"U+{c:04X}" for c in cps)
    cmd = [
        "pyftsubset",
        src_path,
        f"--unicodes={unicodes}",
        "--flavor=woff2",
        "--layout-features=*",
        "--no-hinting",
        "--desubroutinize",
        f"--output-file={out_path}",
    ]
    subprocess.run(cmd, check=True)


def coverage_gap(src_path, corpus):
    """Corpus characters that the source font itself does not contain."""
    font = TTFont(src_path)
    cmap = font.getBestCmap() or {}
    return sorted(ch for ch in corpus if ord(ch) > 0x20 and ord(ch) not in cmap)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 if corpus characters are missing from the written chars file",
    )
    args = parser.parse_args()

    corpus = corpus_chars()
    cps = wanted_codepoints(corpus)
    print(f"Corpus distinct characters: {len(corpus)}")
    print(f"Subset codepoints (corpus + extras): {len(cps)}")

    if args.check:
        if not os.path.exists(CHARS_FILE):
            print("No font-chars.txt yet. Run without --check first.")
            return 1
        with open(CHARS_FILE, encoding="utf-8") as f:
            have = set(f.read())
        missing = sorted(ch for ch in corpus if ch > " " and ch not in have)
        if missing:
            print("Corpus characters outside the subset set:", "".join(missing))
            return 1
        print("OK: every corpus character is in the subset set.")
        return 0

    os.makedirs(OUT_DIR, exist_ok=True)
    write_chars_file(cps)

    for name in FONTS:
        src = os.path.join(SRC_DIR, name)
        base, _ = os.path.splitext(name)
        out = os.path.join(OUT_DIR, f"{base}.woff2")
        subset(src, out, cps)
        gap = coverage_gap(src, corpus)
        before = os.path.getsize(src)
        after = os.path.getsize(out)
        print(
            f"{name}: {before // 1024} KB -> {after // 1024} KB"
            f" ({after * 100 // before}%), corpus chars not in font: {len(gap)}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
