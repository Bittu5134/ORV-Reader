#!/usr/bin/env python3
"""Build a deterministic image context index (JSON + Markdown) and visual contact sheets.

Usage:
  python3 scripts/tools/build_image_context.py --prepare   # Build base manifest + 5x5 contact sheets
  python3 scripts/tools/build_image_context.py --render    # Merge visual notes -> image_context.json & .md
  python3 scripts/tools/build_image_context.py --sync      # Rescan images and placements, rewrite both files

Each record's "visual" block (AI-written description) and "art" block (hand-curated credit and
gallery metadata, read by scripts/build_gallery.py) are kept across every rebuild. Edit "art" by
hand; everything else in a record is derived and gets overwritten. See ART_FIELDS below.
"""

import argparse
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

IMG_ROOT = Path("images")
# Every translation of every book: an image used by any of them gets that placement
BOOK_ROOTS = [
    (m.parent.parent.name, m.parent) for m in sorted(Path("chapters").glob("*/*/0000.md"))
]
TEMP_DIR = Path("temp/image_context")
BASE_MANIFEST = TEMP_DIR / "base_manifest.json"
OUT_JSON = IMG_ROOT / "image_context.json"
OUT_MD = IMG_ROOT / "image_context.md"

IMG_EXTS = {".webp", ".jpg", ".jpeg", ".png"}
MD_IMG_RX = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)(?:\{([^}]*)\})?")
FRONTMATTER_RX = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)
TITLE_RX = re.compile(r"^title:\s*(.+?)\s*$", re.MULTILINE)
INDEX_RX = re.compile(r"^index:\s*(\d+)\s*$", re.MULTILINE)
CATEGORY_RX = re.compile(r"^category:\s*(.+?)\s*$", re.MULTILINE)

ART_FIELDS = (
    "Hand-curated, read by scripts/build_gallery.py for the /gallery page; kept across rebuilds. "
    "kind: official | fan | unsorted (unsorted shows only under All). artist/source: credited on the page, "
    "leave blank if unknown and never guess. credit_basis: the evidence for a credit (not shown). "
    "title, category (scenes | characters | artworks | locations | artifacts | pathways), tags (fixed list "
    "in build_gallery.py TAGS), characters / no_characters (slugs from scripts/assets/characters.json). "
    "Loose art only: book (orv | cont | side), volume (part number), chapter."
)

ROLE_ORDER = {"inline": 0, "cover": 1, "gallery": 2, "unreferenced": 3}


def clean_excerpt(text: str, limit: int = 320, from_end: bool = False) -> str:
    s = re.sub(r"\s+", " ", text).strip()
    if len(s) <= limit:
        return s
    if from_end:
        return "…" + s[-limit:].lstrip()
    return s[:limit].rstrip() + "…"


def is_cutout(im: Image.Image) -> bool:
    if "A" not in im.mode:
        return False
    small = im.getchannel("A")
    if max(small.size) > 128:
        small = small.resize((128, 128))
    data = small.getdata()
    return (sum(1 for a in data if a < 200) / max(len(data), 1)) >= 0.15


def parse_chapter_meta(txt: str, fallback_num: str) -> tuple[str, int, str, str]:
    m = FRONTMATTER_RX.match(txt)
    fm = m.group(1) if m else ""
    body = txt[m.end() :] if m else txt
    tm = TITLE_RX.search(fm)
    im = INDEX_RX.search(fm)
    cm = CATEGORY_RX.search(fm)
    title = tm.group(1).strip().strip('"').strip("'") if tm else ""
    num = int(im.group(1)) if im else (int(fallback_num) if fallback_num.isdigit() else 0)
    category = cm.group(1).strip() if cm else ""
    return title, num, category, body


def scan_placements() -> dict[str, list[dict]]:
    placements: dict[str, list[dict]] = {}
    for book, root in BOOK_ROOTS:
        if not root.exists():
            continue
        for md_path in sorted(root.glob("*.md")):
            raw = md_path.read_text("utf-8", errors="replace")
            title, ch_num, category, body = parse_chapter_meta(raw, md_path.stem)
            lines = body.splitlines()
            in_gallery = False
            gallery_section = ""

            for idx, line in enumerate(lines):
                s = line.strip()
                if s.startswith("## Image Gallery") or s.startswith("## Misc: Gallery"):
                    in_gallery = True
                    gallery_section = ""
                    continue
                if s.startswith("## Pathways Guide"):
                    in_gallery = True
                    gallery_section = "Pathways Guide"
                    continue
                if in_gallery and (s.startswith("# ") or s.startswith("## ")):
                    in_gallery = False
                    gallery_section = ""
                if in_gallery and s.startswith("### "):
                    gallery_section = re.sub(r"\{[^}]*\}", "", s[4:]).strip()
                    continue

                for m in MD_IMG_RX.finditer(line):
                    alt, url, attrs = m.group(1).strip(), m.group(2).strip(), (m.group(3) or "").strip()
                    if "images/" not in url:
                        continue
                    norm_url = re.sub(r"/{2,}", "/", url)
                    rel = "images/" + norm_url.split("images/", 1)[-1]
                    if "hidden-caption" in attrs or alt.lower() == "cover image" or md_path.stem == "0000":
                        kind = "cover"
                    elif in_gallery:
                        kind = "gallery"
                    else:
                        kind = "inline"

                    before_txt = ""
                    after_txt = ""
                    if kind == "inline":
                        prev_chunks = []
                        for j in range(idx - 1, -1, -1):
                            ln = lines[j].strip()
                            if ln.startswith("##") or ln.startswith("!["):
                                if prev_chunks:
                                    break
                                continue
                            if ln in {"---", "___", "***"}:
                                if prev_chunks:
                                    break
                                continue
                            if ln:
                                prev_chunks.append(ln)
                                if sum(len(x) for x in prev_chunks) >= 340:
                                    break
                        before_txt = clean_excerpt(" ".join(reversed(prev_chunks)), 320, from_end=True)

                        next_chunks = []
                        for j in range(idx + 1, len(lines)):
                            ln = lines[j].strip()
                            if ln.startswith("##") or ln.startswith("!["):
                                if next_chunks:
                                    break
                                continue
                            if ln in {"---", "___", "***"}:
                                if next_chunks:
                                    break
                                continue
                            if ln:
                                next_chunks.append(ln)
                                if sum(len(x) for x in next_chunks) >= 240:
                                    break
                        after_txt = clean_excerpt(" ".join(next_chunks), 220, from_end=False)

                    placements.setdefault(rel, []).append(
                        {
                            "book": book,
                            "chapter_file": md_path.as_posix(),
                            "chapter_num": ch_num,
                            "chapter_title": title,
                            "category": category,
                            "line": idx + 1,
                            "kind": kind,
                            "gallery_section": gallery_section if kind == "gallery" else "",
                            "alt": re.sub(r"\*\*|\*|(?<!\w)_{1,2}(?=\S)|(?<=\S)_{1,2}(?!\w)", "", alt).strip(),
                            "context_before": before_txt,
                            "context_after": after_txt,
                        }
                    )
    return placements


def load_license_credits() -> dict[str, list[str]]:
    """Map explicit '(Ch N)' artist credits from license.md by chapter number."""
    by_ch: dict[str, list[str]] = {}
    lic = Path("license.md")
    if not lic.exists():
        return by_ch
    for m in re.finditer(r"[`\"']?([^\s`\"'\[]+)[`\"']?\s*\(([^)]*Ch\s*\d+[^)]*)\)", lic.read_text("utf-8", errors="replace")):
        artist, note = m.group(1), m.group(2)
        for ch in re.findall(r"Ch\s*(\d+)", note):
            by_ch.setdefault(ch, []).append(artist)
    return by_ch


def build_base_records() -> list[dict]:
    placements = scan_placements()
    credits_by_ch = load_license_credits()
    existing_visual: dict[str, dict] = {}
    existing_art: dict[str, dict] = {}
    if OUT_JSON.exists():
        # A broken file must stop the build: rewriting it would drop every hand-curated "art" block
        prev = json.loads(OUT_JSON.read_text("utf-8"))
        for item in prev.get("images", []):
            if item.get("visual"):
                existing_visual[item["path"]] = item["visual"]
            if item.get("art"):
                existing_art[item["path"]] = item["art"]

    all_paths = sorted(
        p.as_posix() for p in IMG_ROOT.rglob("*") if p.is_file() and p.suffix.lower() in IMG_EXTS
    )
    lost = sorted(set(existing_art) - set(all_paths))
    if lost:
        raise SystemExit("Images with an 'art' block are missing on disk; restore them or move the block:\n  " + "\n  ".join(lost))
    records = []
    for rel in all_paths:
        p = Path(rel)
        parts = p.parts
        book = parts[1] if len(parts) > 1 else ""
        folder = "/".join(parts[2:-1]) if len(parts) > 3 else ""
        size_kb = round(p.stat().st_size / 1024, 1)
        w = h = 0
        cutout = False
        try:
            with Image.open(p) as im:
                w, h = im.size
                cutout = is_cutout(im)
        except Exception:
            pass

        pls = placements.get(rel, [])
        if pls:
            primary_role = min((pl["kind"] for pl in pls), key=lambda k: ROLE_ORDER[k])
            sort_ch = min(pl["chapter_num"] for pl in pls)
        else:
            primary_role = "cover" if p.stem == "cover" else "unreferenced"
            sort_ch = 99999

        ch_credits = []
        for pl in pls:
            for c in credits_by_ch.get(str(pl["chapter_num"]), []):
                if c not in ch_credits:
                    ch_credits.append(c)

        records.append(
            {
                "_sort": (ROLE_ORDER[primary_role], book, sort_ch, rel),
                "path": rel,
                "filename": p.name,
                "book": book,
                "folder": folder,
                "role": primary_role,
                "width": w,
                "height": h,
                "aspect": round(w / h, 2) if h else 0,
                "size_kb": size_kb,
                "has_alpha_cutout": cutout,
                "chapter_credits_hint": ch_credits,
                "placements": pls,
                "visual": existing_visual.get(rel, {}),
            }
        )
        if rel in existing_art:
            records[-1]["art"] = existing_art[rel]

    records.sort(key=lambda r: r["_sort"])
    for idx, r in enumerate(records, 1):
        r.pop("_sort", None)
        r["id"] = f"{idx:03d}"
    return records


def make_contact_sheets(records: list[dict], cols: int = 5, rows: int = 5) -> list[str]:
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    for old in TEMP_DIR.glob("sheet_*.jpg"):
        old.unlink()

    tile_w, tile_h = 380, 320
    hdr_h = 44
    pad = 10
    cell_w = tile_w + pad
    cell_h = tile_h + hdr_h + pad
    per_sheet = cols * rows
    total_sheets = math.ceil(len(records) / per_sheet)

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except Exception:
        font = ImageFont.load_default()
        small_font = font

    role_color = {
        "inline": (70, 180, 110),
        "gallery": (80, 140, 220),
        "cover": (220, 165, 60),
        "unreferenced": (160, 110, 180),
    }

    sheet_paths = []
    for s_idx in range(total_sheets):
        chunk = records[s_idx * per_sheet : (s_idx + 1) * per_sheet]
        canvas = Image.new("RGB", (cols * cell_w + pad, rows * cell_h + pad), (34, 35, 40))
        draw = ImageDraw.Draw(canvas)

        for i, rec in enumerate(chunk):
            col = i % cols
            row = i // cols
            x0 = pad + col * cell_w
            y0 = pad + row * cell_h

            # Header bar
            bg_c = role_color.get(rec["role"], (120, 120, 120))
            draw.rectangle([x0, y0, x0 + tile_w, y0 + hdr_h], fill=(48, 50, 56))
            draw.rectangle([x0, y0, x0 + 6, y0 + hdr_h], fill=bg_c)
            ch_lbl = ""
            if rec["placements"]:
                ch_lbl = f"Ch{rec['placements'][0]['chapter_num']}"
            top_txt = f"#{rec['id']} [{rec['role'][:3].upper()}] {ch_lbl}  {rec['width']}x{rec['height']}"
            draw.text((x0 + 11, y0 + 5), top_txt[:42], fill=(240, 240, 245), font=font)
            draw.text((x0 + 11, y0 + 24), rec["filename"][:44], fill=(185, 190, 200), font=small_font)

            # Neutral checkerboard-like backing for transparent cutouts
            img_y = y0 + hdr_h
            img_box_bg = (225, 225, 230) if rec["has_alpha_cutout"] else (20, 20, 24)
            draw.rectangle([x0, img_y, x0 + tile_w, img_y + tile_h], fill=img_box_bg)

            try:
                with Image.open(rec["path"]) as im:
                    im = ImageOps.exif_transpose(im)
                    if im.mode in ("RGBA", "LA", "P"):
                        rgba = im.convert("RGBA")
                        backing = Image.new("RGBA", rgba.size, (225, 225, 230, 255))
                        backing.alpha_composite(rgba)
                        im = backing.convert("RGB")
                    else:
                        im = im.convert("RGB")
                    im.thumbnail((tile_w - 6, tile_h - 6), Image.Resampling.LANCZOS)
                    px = x0 + (tile_w - im.width) // 2
                    py = img_y + (tile_h - im.height) // 2
                    canvas.paste(im, (px, py))
            except Exception as e:
                draw.text((x0 + 12, img_y + 12), f"ERR: {e}", fill=(255, 100, 100), font=small_font)

        out_path = TEMP_DIR / f"sheet_{s_idx + 1:02d}.jpg"
        canvas.save(out_path, "JPEG", quality=82)
        sheet_paths.append(out_path.as_posix())
    return sheet_paths


def render_outputs() -> None:
    if not BASE_MANIFEST.exists():
        raise SystemExit(f"Missing {BASE_MANIFEST}. Run --prepare first.")
    records = json.loads(BASE_MANIFEST.read_text("utf-8"))
    # The manifest may predate art edits: take the current "art" blocks from the live file
    if OUT_JSON.exists():
        live_art = {i["path"]: i["art"] for i in json.loads(OUT_JSON.read_text("utf-8")).get("images", []) if i.get("art")}
        for r in records:
            r.pop("art", None)
            if r["path"] in live_art:
                r["art"] = live_art[r["path"]]

    # Merge visual notes from temp/image_context/notes_*.json (keyed by id or path)
    by_id = {r["id"]: r for r in records}
    by_path = {r["path"]: r for r in records}
    merged_count = 0
    for nf in sorted(TEMP_DIR.glob("notes_*.json")):
        payload = json.loads(nf.read_text("utf-8"))
        for key, note in payload.items():
            target = by_id.get(str(key).zfill(3)) if str(key).isdigit() else by_path.get(key)
            if target is not None:
                target["visual"] = note
                merged_count += 1
    write_outputs(records)
    print(f"Merged {merged_count} note entries.")


def write_outputs(records: list[dict]) -> None:
    counts = {}
    for r in records:
        counts[r["role"]] = counts.get(r["role"], 0) + 1
    with_visual = sum(1 for r in records if r.get("visual"))

    out_doc = {
        "schema_version": 2,
        "art_fields": ART_FIELDS,
        "summary": {
            "total_images": len(records),
            "with_visual_context": with_visual,
            "by_role": counts,
            "with_art": sum(1 for r in records if r.get("art")),
        },
        "images": records,
    }
    OUT_JSON.write_text(json.dumps(out_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Compact, readable Markdown index grouped by role
    md = [
        "# Image Context Index",
        "",
        f"Auto-generated by [build_image_context.py](../scripts/tools/build_image_context.py). "
        f"Total images: **{len(records)}** (`{with_visual}` with visual descriptions).",
        "",
        f"- **Inline:** {counts.get('inline', 0)}",
        f"- **Cover / Titleplates:** {counts.get('cover', 0)}",
        f"- **Gallery:** {counts.get('gallery', 0)}",
        f"- **Unreferenced / Book Assets:** {counts.get('unreferenced', 0)}",
        "",
        "> Machine-readable full context (including surrounding chapter excerpts) lives in [image_context.json](image_context.json).",
        "",
    ]

    sections = [
        ("inline", "Inline Chapter Illustrations"),
        ("cover", "Covers & Titleplates"),
        ("gallery", "End-of-Volume Gallery Illustrations"),
        ("unreferenced", "Unreferenced / Pathway & Book Assets"),
    ]
    for role, heading in sections:
        subset = [r for r in records if r["role"] == role]
        if not subset:
            continue
        md.append(f"## {heading} ({len(subset)})")
        md.append("")
        md.append("| # | Image | Placement | Visual Context | Characters / Mood | Flags | Credit |")
        md.append("|---|---|---|---|---|---|---|")
        for r in subset:
            v = r.get("visual") or {}
            pl_str = "—"
            if r["placements"]:
                pl0 = r["placements"][0]
                sec = f" ({pl0['gallery_section']})" if pl0.get("gallery_section") else ""
                ch_tag = f"Ch {pl0['chapter_num']}" if pl0["chapter_num"] else pl0["chapter_file"]
                pl_str = f"{ch_tag}{sec}"
                if len(r["placements"]) > 1:
                    pl_str += f" (+{len(r['placements'])-1})"
            desc = (v.get("desc") or "").replace("|", "\\|").replace("\n", " ")
            if not desc and r["placements"] and r["placements"][0]["alt"]:
                desc = f"*(alt: {r['placements'][0]['alt']})*"
            chars = ", ".join(v.get("characters", [])) if isinstance(v.get("characters"), list) else str(v.get("characters", ""))
            mood = v.get("mood", "")
            cm = " · ".join(x for x in [chars, mood] if x).replace("|", "\\|")
            flags_list = list(v.get("flags", [])) if isinstance(v.get("flags"), list) else []
            if v.get("spoiler_vol"):
                flags_list.append(f"spoilers:{v['spoiler_vol']}")
            flags = ", ".join(flags_list).replace("|", "\\|")
            rel_from_img_dir = r["path"].removeprefix("images/")
            path_link = f"[`{r['filename']}`]({rel_from_img_dir}) ({r['width']}×{r['height']})"
            art = r.get("art") or {}
            credit = " · ".join(x for x in [art.get("kind", ""), art.get("artist", "")] if x).replace("|", "\\|")
            md.append(f"| {r['id']} | {path_link} | {pl_str} | {desc} | {cm} | {flags} | {credit} |")
        md.append("")

    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(f"Rendered {OUT_JSON} and {OUT_MD}: {len(records)} images, {with_visual} with visual context.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true", help="Scan repo and generate contact sheets")
    ap.add_argument("--render", action="store_true", help="Merge visual notes into image_context.json/.md")
    ap.add_argument("--sync", action="store_true", help="Rescan and rewrite both files without contact sheets")
    args = ap.parse_args()

    if args.sync:
        write_outputs(build_base_records())
        return

    if args.prepare:
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        records = build_base_records()
        BASE_MANIFEST.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        sheets = make_contact_sheets(records)
        counts = {}
        for r in records:
            counts[r["role"]] = counts.get(r["role"], 0) + 1
        print(f"Prepared {len(records)} records in {BASE_MANIFEST}")
        print(f"Role counts: {counts}")
        print(f"Generated {len(sheets)} contact sheets: {sheets[0]} .. {sheets[-1]}")
    if args.render:
        render_outputs()
    if not args.prepare and not args.render:
        ap.print_help()


if __name__ == "__main__":
    main()
