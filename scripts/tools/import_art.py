"""Import downloaded fan/official art into images/art/ for the web gallery.

Usage (run from the repository root):
    python scripts/tools/import_art.py temp/drive_inbox            # dry run: prints the plan
    python scripts/tools/import_art.py temp/drive_inbox --apply    # converts and writes files

The inbox is a downloaded folder tree (e.g. the Drive folder unzipped). Each image becomes
images/art/<folder-slug>/<clean-name>.webp, capped at MAX_EDGE px on its long side.

Metadata: for every new image an "art" stub is added to its record in images/image_context.json
(a minimal record is created; run scripts/tools/build_image_context.py --sync to fill in the rest),
with a suggested kind, book, volume and tags taken from its folder name. Existing "art" blocks are
never overwritten. Review the stubs and fill in artist and source before publishing; the page shows
"Artist unknown" for blanks, and artist names must never be guessed.
"""

import argparse
import json
import re
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
ART_DIR = REPO_ROOT / "images" / "art"
CONTEXT_FILE = REPO_ROOT / "images" / "image_context.json"
SOURCE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
MAX_EDGE = 2000
WEBP_QUALITY = 88
VOLUME_RE = re.compile(r"volume\s*(\d+)", re.IGNORECASE)
FOLDER_TAGS = {"ships": "ship", "ship": "ship", "comics": "comic", "comic": "comic",
               "memes": "meme", "meme": "meme", "chibis": "chibi", "chibi": "chibi"}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "art"


def suggest_stub(folder_name: str) -> dict:
    """Suggest metadata from a folder name. Everything here is a hint the reviewer confirms."""
    lowered = folder_name.lower()
    stub = {"kind": "official" if "official" in lowered else "fan", "book": "orv"}
    if "circle of inevitability" in lowered or lowered.startswith("z. coi"):
        stub["book"] = "coi"
    match = VOLUME_RE.search(folder_name)
    if match:
        stub["volume"] = int(match.group(1))
    # Folder names map onto the gallery's fixed tag list (TAGS in build_gallery.py)
    words = set(slugify(folder_name).split("_"))
    stub["tags"] = [tag for word, tag in FOLDER_TAGS.items() if word in words]
    return stub


def plan_imports(inbox: Path, existing_names: set[str]) -> list[dict]:
    """Walk the inbox and plan one output per source image. Nothing is written here."""
    plans = []
    for src in sorted(inbox.rglob("*")):
        if not src.is_file() or src.suffix.lower() not in SOURCE_EXTS:
            continue
        rel_parent = src.parent.relative_to(inbox)
        folder_slug = "/".join(slugify(part) for part in rel_parent.parts) or "unsorted"
        base = slugify(src.stem)[:64] or "art"
        out_rel = f"art/{folder_slug}/{base}.webp"
        n = 2
        while out_rel in existing_names:
            out_rel = f"art/{folder_slug}/{base}_{n}.webp"
            n += 1
        existing_names.add(out_rel)
        folder_hint = rel_parent.parts[-1] if rel_parent.parts else inbox.name
        plans.append({"src": src, "rel": out_rel, "stub": suggest_stub(folder_hint)})
    return plans


def convert(src: Path, dest: Path) -> tuple[int, int]:
    with Image.open(src) as im:
        im.seek(0)
        keeps_alpha = "A" in im.getbands() or "transparency" in im.info
        im = im.convert("RGBA" if keeps_alpha else "RGB")
        im.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.save(dest, "WEBP", quality=WEBP_QUALITY, method=6)
        return im.size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("inbox", type=Path, help="Folder tree of downloaded images")
    parser.add_argument("--apply", action="store_true", help="Write files and metadata (default: dry run)")
    args = parser.parse_args()

    inbox = args.inbox.resolve()
    if not inbox.is_dir():
        raise SystemExit(f"Not a folder: {inbox}")

    data = json.loads(CONTEXT_FILE.read_text(encoding="utf-8"))
    records = {r["path"]: r for r in data.setdefault("images", [])}
    taken = {p.removeprefix("images/") for p in records}
    if ART_DIR.exists():
        taken |= {p.relative_to(REPO_ROOT / "images").as_posix() for p in ART_DIR.rglob("*.webp")}
    plans = plan_imports(inbox, taken)
    if not plans:
        raise SystemExit("No images found in the inbox.")

    new_stubs = 0
    for plan in plans:
        out_rel = plan["rel"]
        print(f"{plan['src'].relative_to(inbox)} -> images/{out_rel}")
        path = f"images/{out_rel}"
        if not records.get(path, {}).get("art"):
            new_stubs += 1
        if args.apply:
            size = convert(plan["src"], REPO_ROOT / path)
            print(f"    wrote {size[0]}x{size[1]}")
            rec = records.get(path)
            if rec is None:
                rec = records[path] = {"path": path, "filename": Path(out_rel).name}
                data["images"].append(rec)
            rec.setdefault("art", {**plan["stub"], "artist": "", "source": "", "title": ""})

    print(f"\n{len(plans)} image(s), {new_stubs} new metadata stub(s).")
    if args.apply:
        CONTEXT_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Updated {CONTEXT_FILE.relative_to(REPO_ROOT)}. Run scripts/tools/build_image_context.py --sync, "
              "fill in artist and source, then run scripts/build_gallery.py.")
    else:
        print("Dry run: nothing written. Re-run with --apply.")


if __name__ == "__main__":
    main()
