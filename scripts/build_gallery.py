"""Gallery index for the website (a slimmer port of Lotm-Reader's build_gallery.py).

Collects every illustration referenced by a chapter (any TL) plus loose art in images/misc/,
tags it with book / part / kind / characters, writes small WebP thumbnails and emits

  website/src/_data/gallery.json     (read by website/src/gallery.njk)
  website/thumbs/<rel>.webp          (generated, gitignored; served as /assets/thumbs/)

Run from the repo root after scripts/build_web.py (it reuses website/src/_data/books.json):
  python scripts/build_gallery.py
"""

import json
import re
from pathlib import Path

import imagesize
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "images"
BOOKS_JSON = ROOT / "website/src/_data/books.json"
OUT_JSON = ROOT / "website/src/_data/gallery.json"
THUMBS = ROOT / "website/thumbs"
CHARACTERS = ROOT / "scripts/assets/characters.json"
OVERRIDES = ROOT / "scripts/assets/gallery_overrides.json"
THUMB_HEIGHT = 360

IMG_RE = re.compile(r"!\[([^\]]*)\]\(\.\./\.\./\.\./images/([^)\s]+)\)(\{[^}]*\})?")


def words(s: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", s.lower()).strip() + " "


def thumb(rel: str) -> tuple[str, int, int]:
    src = IMAGES / rel
    dest = THUMBS / Path(rel).with_suffix(".webp")
    if not dest.exists() or dest.stat().st_mtime < src.stat().st_mtime:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            if im.height > THUMB_HEIGHT:
                im = im.resize((round(im.width * THUMB_HEIGHT / im.height), THUMB_HEIGHT), Image.LANCZOS)
            im.save(dest, "WEBP", quality=72, method=6)
    w, h = imagesize.get(dest)
    return f"/assets/thumbs/{Path(rel).with_suffix('.webp').as_posix()}", w, h


def main():
    books = json.loads(BOOKS_JSON.read_text(encoding="utf-8"))
    chars = json.loads(CHARACTERS.read_text(encoding="utf-8"))["characters"]
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8")) if OVERRIDES.exists() else {}
    items, seen = [], set()

    for book_id in books["order"]:
        book = books["books"][book_id]
        sections = {s["id"]: s["title"] for s in book.get("sections", [])}
        for ch in book["chapters"]:
            # the image set is shared between translations: read the best TL's file
            tl = min(ch["tls"], key=lambda t: book["tls"][t]["priority"])
            text = (ROOT / ch["tls"][tl]["path"]).read_text(encoding="utf-8")
            for alt, rel, attrs in IMG_RE.findall(text):
                if rel in seen or not (IMAGES / rel).exists():
                    continue
                seen.add(rel)
                w, h = imagesize.get(IMAGES / rel)
                t_src, tw, th = thumb(rel)
                kind = "cover" if "cover" in (attrs or "") or rel.split("/")[-1].startswith("cover") else "illustration"
                caption = alt.strip() if alt.strip() and alt.strip().lower() not in ("cover", "image") else ""
                items.append({
                    "src": f"/assets/images/{rel}", "thumb": t_src, "w": w, "h": h, "tw": tw, "th": th,
                    "book": book_id, "bookLabel": book.get("shortTitle", book_id),
                    "section": sections.get(ch["section"], ch["section"]), "kind": kind,
                    "chapter": ch["slug"], "chapterTitle": ch["tls"][tl]["title"],
                    "url": f"/stories/{book_id}/read/ch_{ch['slug']}",
                    "caption": caption, "_hay": words(rel + " " + alt),
                })

    misc = IMAGES / "misc"
    for f in sorted(misc.glob("*.webp")) if misc.exists() else []:
        rel = f.relative_to(IMAGES).as_posix()
        w, h = imagesize.get(f)
        t_src, tw, th = thumb(rel)
        items.append({
            "src": f"/assets/images/{rel}", "thumb": t_src, "w": w, "h": h, "tw": tw, "th": th,
            "book": "misc", "bookLabel": "Fan art", "section": "", "kind": "fanart",
            "chapter": None, "chapterTitle": "", "url": None,
            "caption": overrides.get("captions", {}).get(rel, f.stem.replace("_", " ").title()),
            "_hay": words(rel),
        })

    extra = overrides.get("characters", {})
    for it in items:
        rel = it["src"].removeprefix("/assets/images/")
        tags = [cid for cid, c in chars.items() if any(f" {a} " in it["_hay"] for a in c["aliases"])]
        tags += [c for c in extra.get(rel, []) if c not in tags]
        it["characters"] = tags
        del it["_hay"]

    used = sorted({c for it in items for c in it["characters"]}, key=lambda c: chars[c]["name"])
    out = {
        "items": items,
        "characters": [{"id": c, "name": chars[c]["name"]} for c in used],
        "books": [{"id": b, "label": books["books"][b].get("shortTitle", b)} for b in books["order"]
                  if any(i["book"] == b for i in items)],
        "kinds": [{"id": "illustration", "label": "Illustrations"}, {"id": "cover", "label": "Covers"}, {"id": "fanart", "label": "Fan art"}],
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"gallery: {len(items)} images, {len(used)} characters tagged")


if __name__ == "__main__":
    main()
