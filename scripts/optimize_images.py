"""In-place image optimiser for images/ (ported from Lotm-Reader).

- Non-WebP images (jpg, png, …) -> high-quality WebP (q92, method 6, metadata stripped,
  no resize) and the original is deleted. images/ stays near-master quality: the website
  serves these files and scripts/build_epub.py derives smaller EPUB copies from them.
- WebP files with unsafe names are renamed to [a-z0-9_] (never overwriting anything).
- Chapter Markdown that points at a renamed/converted file is updated automatically.

Requires ImageMagick (`magick`, or `convert` on IM6).

Usage (repo root):  python scripts/optimize_images.py
"""

import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "images"
CHAPTERS_DIR = ROOT / "chapters"
VALID_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".avif", ".gif")


def gh_log(msg, kind="info"):
    if kind == "group":
        print(f"::group::{msg}", flush=True)
    elif kind == "endgroup":
        print("::endgroup::", flush=True)
    elif kind == "error":
        print(f"::error::{msg}", flush=True)
    else:
        print(msg, flush=True)


def magick_bin():
    exe = shutil.which("magick") or shutil.which("convert")
    if not exe:
        raise SystemExit("ImageMagick not found (need `magick` or `convert` on PATH)")
    return exe


def clean_name(filename, taken, max_len=64):
    stem = re.sub(r"[^a-z0-9]+", "_", Path(filename).stem.lower()).strip("_")[:max_len] or "img"
    candidate, n = f"{stem}.webp", 2
    while candidate in taken:
        candidate = f"{stem[: max_len - 4]}_{n}.webp"
        n += 1
    return candidate


def process(args):
    src, dest, magick = args
    src, dest = Path(src), Path(dest)
    try:
        if src.suffix.lower() == ".webp":
            if src == dest:
                return "skip", src, dest
            if dest.exists():
                return f"ERROR collision {src.name} -> {dest.name}", src, dest
            src.rename(dest)
            return "renamed", src, dest
        if dest.exists():
            return f"ERROR collision {src.name} -> {dest.name}", src, dest
        subprocess.run(
            [magick, str(src), "-quality", "92", "-define", "webp:method=6", "-strip", str(dest)],
            check=True, capture_output=True,
        )
        src.unlink()
        return "converted", src, dest
    except subprocess.CalledProcessError as e:
        return f"ERROR converting {src.name}: {e.stderr.decode(errors='replace').strip()}", src, dest
    except OSError as e:
        return f"ERROR {src.name}: {e}", src, dest


def rewrite_chapter_links(moves):
    """Point chapter Markdown at the new file names (../../../images/<rel>)."""
    if not moves or not CHAPTERS_DIR.exists():
        return 0
    rel_moves = {
        old.relative_to(SOURCE_DIR).as_posix(): new.relative_to(SOURCE_DIR).as_posix() for old, new in moves
    }
    # chapters may already reference the final .webp name; also map that form
    for old, new in list(rel_moves.items()):
        rel_moves.setdefault(str(Path(old).with_suffix(".webp").as_posix()), new)
    pattern = re.compile(r"(\.\./\.\./\.\./images/)([^)\s]+)")
    changed = 0
    for md in CHAPTERS_DIR.rglob("*.md"):
        text = md.read_text(encoding="utf-8")
        new_text = pattern.sub(lambda m: m.group(1) + rel_moves.get(m.group(2), m.group(2)), text)
        if new_text != text:
            md.write_text(new_text, encoding="utf-8")
            changed += 1
    return changed


def main():
    magick = magick_bin()
    gh_log("Scanning images/", "group")
    tasks = []
    for root, _dirs, files in os.walk(SOURCE_DIR):
        root = Path(root)
        candidates = sorted(f for f in files if f.lower().endswith(VALID_EXTS))
        taken, assigned = set(), {}
        for f in candidates:  # pass 1: keep already-clean WebP names (never break links)
            if f.endswith(".webp") and re.fullmatch(r"[a-z0-9_]+\.webp", f):
                assigned[f] = f
                taken.add(f)
        for f in candidates:  # pass 2: clean unique names for everything else
            if f not in assigned:
                assigned[f] = clean_name(f, taken)
                taken.add(assigned[f])
        tasks += [(str(root / f), str(root / assigned[f]), magick) for f in candidates]
    gh_log(f"{len(tasks)} images found", "info")
    gh_log("", "endgroup")

    work = [t for t in tasks if t[0] != t[1]]
    if not work:
        gh_log("Nothing to do: every image is already a clean WebP.")
        return

    gh_log(f"Processing {len(work)} images", "group")
    moves, errors = [], 0
    with ProcessPoolExecutor() as ex:
        futures = [ex.submit(process, t) for t in work]
        for i, fut in enumerate(as_completed(futures), 1):
            status, src, dest = fut.result()
            if status.startswith("ERROR"):
                errors += 1
                gh_log(status, "error")
            else:
                moves.append((src, dest))
                print(f"[{i}/{len(work)}] {status}: {src.name} -> {dest.name}", flush=True)
    gh_log("", "endgroup")

    changed = rewrite_chapter_links(moves)
    gh_log(f"Done: {len(moves)} images processed, {errors} errors, {changed} chapter files updated")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
