#!/usr/bin/env python3
"""Convert the legacy ORV-Reader .txt chapters to the Markdown chapter layout.

The old site stored one chapter per .txt file with ORV-specific line tags
(<title>, <!>, <@>, <#>, <&>, <?>, <img>, <cover>, + windows, ++ boxes).
This tool writes the Markdown layout used by scripts/build_web.py and
scripts/build_epub.py:

    chapters/<book>/<tl>/0000.md   master file (EPUB metadata, front matter, part placeholders)
    chapters/<book>/<tl>/NNNN.md   one chapter, YAML front matter + Markdown body
    images/<book>/...              chapter illustrations (clean file names, original format)

Usage:
  python3 scripts/tools/txt_to_md.py --src <dir with orv/ cont/ side/ .txt folders> [--force]
  python3 scripts/tools/txt_to_md.py --src old --images old_images --meta old_meta --apply-images

Without --force, chapters that already have a Markdown file are left alone, so the
tool can be re-run to pick up .txt chapters added to an older branch.
See contributing.md for the Markdown syntax this produces.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHAPTERS_OUT = ROOT / "chapters"
IMAGES_OUT = ROOT / "images"

# book id -> source folder, translation id, file name -> slug
BOOKS = {
    "orv": {"src": "orv", "tl": "fan", "slug": lambda stem: int(stem.replace("chap_", ""))},
    "cont": {"src": "cont", "tl": "mtl", "slug": lambda stem: int(stem)},
    "side": {"src": "side", "tl": "fan", "slug": lambda stem: int(stem)},
}

# Parts of the story. The main story's parts follow the "Cover Part N" artwork
# (Part 4 ends at Episode 92, Part 5 runs from Episode 93 to the Epilogue).
ORV_PARTS = [(1, 0, 35), (2, 36, 53), (3, 54, 70), (4, 71, 92), (5, 93, 10_000)]
CONT_PARTS = [(6, 553, 794), (7, 795, 100_000)]

# Inline HTML kept as HTML: lowercase tags only, bare (<i>, </i>, <br/>) or, for the tags that
# need them, with name="value" attributes. Anything else, like <Sub Scenario: Election>, is text.
ALLOWED_TAGS = r"(?:br|i|b|u|s|em|strong|sup|sub|small|ruby|rt|rp|span)"
ATTR_TAGS = r"(?:a|img|span)"
ALLOWED_TAG_RX = re.compile(
    rf"</?{ALLOWED_TAGS}\s*/?>|</{ATTR_TAGS}>|<{ATTR_TAGS}(?:\s+[a-z-]+=(?:\"[^\"]*\"|'[^']*'))+\s*/?>"
)
MARKERS = {"<!>": "!>", "<@>": "@>", "<#>": "#>", "<&>": "&>", "<?>": "?>"}


# --------------------------------------------------------------------------
# Titles, episodes and parts
# --------------------------------------------------------------------------


def parse_title(book: str, raw: str) -> dict:
    """Split a <title> line into the display title and episode information."""
    raw = raw.strip()
    info = {"heading": raw, "title": raw, "episode": "", "episode_num": None, "epilogue": False}

    if book == "orv":
        m = re.match(r"Ch\s*\d+\s*:\s*(.*)$", raw)
        title = m.group(1).strip() if m else raw
        info["title"] = title
        if title.lower().startswith("prologue"):
            info.update(episode="Prologue", episode_num=0)
        elif em := re.match(r"Epilogue\s*(\d+)", title, re.I):
            info.update(episode=f"Epilogue {em.group(1)}", episode_num=None, epilogue=True)
        elif em := re.match(r"Ep\.?\s*(\d+)", title, re.I):
            info.update(episode=f"Episode {em.group(1)}", episode_num=int(em.group(1)))
    elif book == "cont":
        title = re.sub(r"^\d+\s+", "", raw).strip()
        info["title"] = title
        if title.lower().startswith("prologue"):
            info.update(episode="Prologue", episode_num=0)
        elif em := re.match(r"Episode\s*(\d+)", title, re.I):
            info.update(episode=f"Episode {em.group(1)}", episode_num=int(em.group(1)))
    else:
        m = re.match(r"(?:Story|Chapter)\s*\d+\s*[—–-]\s*(.*)$", raw)
        info["title"] = m.group(1).strip() if m else raw
    return info


def part_for(book: str, slug: int, info: dict) -> tuple[str, str]:
    """(category, section) for a chapter, e.g. ("Part 1", "part1")."""
    if book == "orv":
        if info["epilogue"]:
            n = ORV_PARTS[-1][0]
        else:
            ep = info["episode_num"] or 0
            n = next(p for p, lo, hi in ORV_PARTS if lo <= ep <= hi)
        return f"Part {n}", f"part{n}"
    if book == "cont":
        n = next(p for p, lo, hi in CONT_PARTS if lo <= slug <= hi)
        return f"Part {n}", f"part{n}"
    return "One Shots", "oneshots"


# --------------------------------------------------------------------------
# Images
# --------------------------------------------------------------------------


def slugify(text: str, limit: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    if len(s) > limit:
        s = s[:limit].rsplit("_", 1)[0] or s[:limit]
    return s or "img"


class ImagePlan:
    """Assigns every legacy image a clean path under images/ and records the moves."""

    def __init__(self, src_dir: Path):
        self.src_dir = src_dir
        self.files = {p.name: p for p in src_dir.iterdir() if p.is_file()} if src_dir.exists() else {}
        self.by_stem = {}
        for name in self.files:
            self.by_stem.setdefault(Path(name).stem.lower(), name)
        self.moves: dict[str, str] = {}  # legacy file name -> path under images/
        self.used: set[str] = set()

    def resolve(self, name: str) -> str | None:
        """Find the legacy file, tolerating a wrong extension (e.g. .jpeg for .jpg)."""
        if name in self.files:
            return name
        return self.by_stem.get(Path(name).stem.lower())

    def target(self, legacy: str, book: str, cover: bool) -> str:
        if legacy in self.moves:
            return self.moves[legacy]
        stem, ext = Path(legacy).stem, Path(legacy).suffix.lower()
        ext = ".jpg" if ext == ".jpeg" else ext
        if cover:
            base = f"{book}/book/{slugify(stem, 60)}"
        else:
            m = re.match(r"^(\d+)\s*-\s*(.*)$", stem)
            num, caption = (int(m.group(1)), m.group(2)) if m else (0, stem)
            base = f"{book}/{num:04d}_{slugify(caption)}"
        rel, n = f"{base}{ext}", 2
        while rel.lower() in self.used:
            rel, n = f"{base}_{n}{ext}", n + 1
        self.used.add(rel.lower())
        self.moves[legacy] = rel
        return rel


def caption_from_filename(name: str) -> str:
    stem = Path(name).stem
    stem = re.sub(r"^\d+\s*-\s*", "", stem)
    stem = re.sub(r"\s*\(\d+\)$", "", stem)
    return stem.strip()


def cover_alt(name: str) -> str:
    """Alt text for a <cover> image."""
    stem = Path(name).stem
    if m := re.match(r"Cover Part (\d+) - \d+ - Vol (\d+) - (.*)$", stem):
        return f"Part {m.group(1)}, Volume {m.group(2)} ({m.group(3)})"
    if m := re.match(r"Cover Part (\d+) - \d+$", stem):
        return f"Part {m.group(1)}"
    if m := re.match(r"Cover \d+ - (Episodes.*)$", stem):
        return f"Part cover ({m.group(1)})"
    if m := re.match(r"Cover (\d+)$", stem):
        return f"Cover art (Chapter {int(m.group(1))})"
    return caption_from_filename(name)


# --------------------------------------------------------------------------
# Text conversion
# --------------------------------------------------------------------------


def escape_inline(text: str) -> str:
    """Escape Markdown syntax so the line renders exactly as the old site showed it."""
    text = text.replace("\\", "\\\\")
    for ch in "*~^$`":
        text = text.replace(ch, "\\" + ch)
    # Keep the handful of HTML tags the old site passed through; escape every other "<"
    out, pos = [], 0
    for m in ALLOWED_TAG_RX.finditer(text):
        out.append(text[pos : m.start()].replace("<", "\\<"))
        out.append(m.group(0))
        pos = m.end()
    out.append(text[pos:].replace("<", "\\<"))
    return "".join(out)


def escape_line_start(text: str) -> str:
    """Escape block syntax (lists, quotes, tables) at the start of a paragraph."""
    if re.match(r"^[-+](\s|$)", text):
        return "\\" + text
    if text.startswith((">", "|")):
        return "\\" + text
    if m := re.match(r"^(\d+|[A-Za-z])([.)])(\s|$)", text):
        return f"{m.group(1)}\\{m.group(2)}{text[m.end(2):]}"
    if m := re.match(r"^\((\d+|[A-Za-z]+)\)(\s|$)", text):
        return "\\" + text
    if re.match(r"^#+(\s|$)", text):
        return "\\" + text
    return text


def convert_line(line: str) -> str:
    """One legacy line -> one Markdown paragraph (or '' to drop it)."""
    s = line.strip()
    if not s:
        return ""
    if s in {"***", "---", "* * *"}:
        return "***"
    for tag, marker in MARKERS.items():
        if s.startswith(tag):
            body = escape_inline(s[len(tag) :].strip())
            return f"{marker} {body}" if body else ""
    if m := re.match(r"^#\s+(.+)$", s):
        # In-chapter section titles ("# Cheon Inho's Station") become sub-headings
        return f"### {escape_inline(m.group(1).strip())}"
    return escape_line_start(escape_inline(s))


def image_line(kind: str, line: str, book: str, plan: ImagePlan, notes: list, part_cover: bool = False) -> str:
    parts = re.findall(r"\[(.*?)\]", line)
    name = parts[0].strip() if parts else ""
    alt = parts[1].strip() if len(parts) > 1 else ""
    legacy = plan.resolve(name)
    if legacy is None:
        notes.append(f"missing image: {name}")
        return ""
    if legacy != name:
        notes.append(f"image reference fixed: {name} -> {legacy}")
    if kind == "cover":
        alt = cover_alt(legacy)
    elif not alt:
        alt = caption_from_filename(legacy)
    rel = plan.target(legacy, book, cover=(kind == "cover"))
    alt = alt.replace("[", "(").replace("]", ")")
    # The first cover of a part's first chapter is the part cover: the gallery uses it as the
    # volume cover and the EPUB shows it full-page on the part's title page.
    attrs = '{.hidden-caption fetchpriority="high"}' if part_cover else "{.hidden-caption}"
    return f"![{alt}](../../../images/{rel}){attrs}"


def convert_body(lines: list[str], book: str, plan: ImagePlan, notes: list, first_in_part: bool) -> tuple[list[str], list[str]]:
    """Returns (cover_blocks, body_blocks). Covers go above the chapter heading."""
    covers, blocks = [], []
    i = 0
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if s in {"+", "++"}:
            close = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == s), None)
            if close is None:
                notes.append(f"unclosed '{s}' block at line {i + 1}: kept as text")
                blocks.append("\\" + s)
                i += 1
                continue
            inner = [convert_line(x) for x in lines[i + 1 : close]]
            inner = [x for x in inner if x]
            if s == "+" and inner and re.fullmatch(r"\\?\[.*\]", inner[0]):
                pass  # first bracketed line is the window title (see orv.lua)
            kind = "window" if s == "+" else "box"
            blocks.append(f"::: {kind}\n" + "\n\n".join(inner) + "\n:::")
            i = close + 1
            continue
        if s.startswith("<img>") or s.startswith("<cover>"):
            kind = "cover" if s.startswith("<cover>") else "img"
            part_cover = kind == "cover" and first_in_part and not covers and not blocks
            md = image_line(kind, s, book, plan, notes, part_cover)
            if md:
                (covers if kind == "cover" and not blocks else blocks).append(md)
            i += 1
            continue
        if s.startswith("<list>"):
            notes.append("dropped <list> tag")
            i += 1
            continue
        md = convert_line(raw)
        if md:
            blocks.append(md)
        i += 1
    # Trailing scene breaks add nothing
    while blocks and blocks[-1] == "***":
        blocks.pop()
    return covers, blocks


def yaml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def chapter_markdown(meta: dict, covers: list[str], heading: str, blocks: list[str]) -> str:
    fm = ["---"]
    for key in ("category", "discussion", "episode", "index", "section", "slug", "title"):
        val = meta.get(key)
        if val is None or val == "":
            continue
        fm.append(f"{key}: {val if isinstance(val, int) else yaml_str(str(val))}")
    fm.append("---")
    parts = ["\n".join(fm), ""]
    parts.extend(c + "\n" for c in covers)
    parts.append(f"## {escape_inline(heading)}\n")
    parts.append("\n\n".join(blocks))
    return "\n".join(parts).rstrip() + "\n"


# --------------------------------------------------------------------------
# Master files (0000.md)
# --------------------------------------------------------------------------

BOOK_META = {
    "orv": {
        "title": "Omniscient Reader's Viewpoint",
        "subtitle": "",
        "description": (
            "Only I know the end of this world. Kim Dokja, an ordinary office worker, has spent over a decade "
            "reading the web novel \u201cThree Ways to Survive the Apocalypse.\u201d When the novel becomes reality, "
            "he is the only person who knows how the story ends, and he sets out to change it."
        ),
        "subjects": ["Fantasy", "Apocalypse", "Action", "Regression", "System"],
        "position": 1,
        "uuid": "9c0b7c1e-6a2f-5d8a-9f2e-0b6f6f1a0001",
    },
    "cont": {
        "title": "Omniscient Reader's Viewpoint: Sequel",
        "subtitle": "Side Stories (Chapter 553+)",
        "description": (
            "The story of Lee Hakhyun, the author of ORV from another worldline, who finds himself inside "
            "\u201cWays of Survival\u201d together with other ORV readers, while the scenarios have been thrown into "
            "chaos by the readers and the Kim Dokja Company."
        ),
        "subjects": ["Fantasy", "Apocalypse", "Action", "Meta Fiction"],
        "position": 2,
        "uuid": "9c0b7c1e-6a2f-5d8a-9f2e-0b6f6f1a0002",
    },
    "side": {
        "title": "Omniscient Reader's Viewpoint: One Shots",
        "subtitle": "Short Stories",
        "description": (
            "A collection of short stories released after the main story ended. They can be read at any time "
            "after finishing the main story."
        ),
        "subjects": ["Fantasy", "Short Stories"],
        "position": 3,
        "uuid": "9c0b7c1e-6a2f-5d8a-9f2e-0b6f6f1a0003",
    },
}

TL_META = {
    "fan": ("Fan Translation", "Community Translators, ORV-Reader"),
    "mtl": ("Edited MTL", "Community Editors, ORV-Reader"),
    "sample": ("Sample TL", "Placeholder (copy of the default translation)"),
}


def master_markdown(book: str, tl: str, sections: list[tuple[str, str, bool]]) -> str:
    bm = BOOK_META[book]
    tl_label, translator = TL_META[tl]
    subjects = "\n".join(f'  - text: "{s}"' for s in bm["subjects"])
    uuid = bm["uuid"] if tl != "sample" else bm["uuid"][:-4] + "9" + bm["uuid"][-3:]
    head = f"""---
title:
  - type: main
    text: {yaml_str(bm["title"])}
{f'  - type: subtitle{chr(10)}    text: {yaml_str(bm["subtitle"])}{chr(10)}' if bm["subtitle"] else ""}creator:
  - role: author
    text: "Sing Shong (singNsong)"
contributor:
  - role: illustrator
    text: "Blackbox"
  - role: translator
    text: {yaml_str(translator)}
identifier:
  - scheme: URN
    text: "urn:uuid:{uuid}"
language: en-US
subject:
{subjects}
description: >
  {bm["description"]}
rights: "All rights belong to the original author and licensed platforms."
publisher: "ORV-Reader"
belongs-to-collection: "Omniscient Reader's Viewpoint"
group-position: {bm["position"]}

metaBook: {book}
metaTl: {tl}
metaTlLabel: {yaml_str(tl_label)}

page-progression-direction: ltr
accessModes:
  - textual
accessibilityFeatures:
  - alternativeText
  - readingOrder
  - structuralNavigation
  - tableOfContents
accessibilitySummary: "This EPUB is a compiled version of the web novel chapters with structural navigation and a table of contents."
---

# Foreword {{epub:type=foreword}}

**{bm["title"]}** (전지적 독자 시점) is a Korean web novel written by **Sing Shong (싱숑)** and illustrated by **Blackbox (검넴)**.

This edition is a community-driven build by the **ORV-Reader Project**, available online at [orv.pages.dev](https://orv.pages.dev). The translation has been a collaborative project, edited by many community members. For everyone who has contributed, see the [contributor list on GitHub](https://github.com/Bittu5134/ORV-Reader/graphs/contributors).

---

- **Compiled & Edited by:** ORV-Reader Project
- **Translation:** {tl_label} ({translator})
- **Illustrations by:** Blackbox (검넴)
- **Last Updated:** {{{{DATE}}}}
- **EPUB Type:** {{{{TYPE}}}}

---

## Feedback and Corrections {{.unnumbered .unlisted}}

If you find any errors, typos or translation issues, please report them on our [Discord server](https://discord.gg/CZdNvKaNNr) or edit the chapter on [GitHub](https://github.com/Bittu5134/ORV-Reader).

## Compatibility Check {{.unnumbered .unlisted}}

If the box with the text "[Main Scenario #1]" below is not visible, please use a reader that supports EPUB 3 styling (the Legacy edition is made for older devices).

::: window
[Main Scenario #1]

A box should surround this text.
:::
"""
    body = []
    for label, sec_id, has_cover in sections:
        cls = " .epub-invis" if has_cover else ""
        body.append(f"# {label} {{epub:type=titlepage{cls}}}\n\n<!-- [{sec_id}] -->\n")
    tail = """# Afterword {epub:type=appendix}

Thank you for reading.

Want to know what happens next? Continue on [orv.pages.dev](https://orv.pages.dev).
"""
    return head + "\n" + "\n".join(body) + "\n" + tail


def section_label(book: str, category: str, chapters: list[dict]) -> str:
    """'Part 1: Prologue – Episode 35' style labels for the EPUB and gallery."""
    if book == "side":
        return "One Shots"
    eps = [c["episode"] for c in chapters if c["episode"]]
    if not eps:
        return category
    first, last = eps[0], eps[-1]
    if first == last:
        return f"{category}: {first}"
    if first.startswith("Episode") and last.startswith("Episode"):
        return f"{category}: Episodes {first.split()[1]}\u2013{last.split()[1]}"
    return f"{category}: {first} \u2013 {last.split()[0] if last.startswith('Epilogue') else last}"


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def load_discussions(meta_dir: Path, book: str) -> dict[int, int]:
    path = meta_dir / f"{book}.json"
    if not path.exists():
        return {}
    return {int(item["index"]): int(item["discussion"]) for item in json.loads(path.read_text("utf-8")) if item.get("discussion")}


def convert_book(book: str, src_root: Path, meta_dir: Path, plan: ImagePlan, force: bool, report: dict) -> list[dict]:
    cfg = BOOKS[book]
    src = src_root / cfg["src"]
    out_dir = CHAPTERS_OUT / book / cfg["tl"]
    out_dir.mkdir(parents=True, exist_ok=True)
    discussions = load_discussions(meta_dir, book)
    files = sorted(src.glob("*.txt"), key=lambda p: cfg["slug"](p.stem))
    chapters = []
    prev_section = None
    for order, path in enumerate(files, start=1):
        slug = cfg["slug"](path.stem)
        text = path.read_text("utf-8").replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
        lines = text.split("\n")
        title_line = lines[0][len("<title>") :] if lines and lines[0].startswith("<title>") else f"Chapter {slug}"
        info = parse_title(book, title_line)
        category, section = part_for(book, slug, info)
        index = slug if book != "side" else order
        legacy_index = (slug - 1) if book != "side" else order - 1
        notes: list[str] = []
        first_in_part = section != prev_section
        prev_section = section
        covers, blocks = convert_body(lines[1:], book, plan, notes, first_in_part)
        meta = {
            "category": category,
            "discussion": discussions.get(legacy_index),
            "episode": info["episode"],
            "index": index,
            "section": section,
            "slug": slug,
            "title": info["title"],
        }
        chapters.append({**meta, "has_part_cover": any('fetchpriority="high"' in c for c in covers)})
        dest = out_dir / f"{slug:04d}.md"
        if dest.exists() and not force:
            continue
        dest.write_text(chapter_markdown(meta, covers, info["heading"], blocks), "utf-8")
        if notes:
            report[f"{book}/{path.name}"] = notes
    # Master file
    sections, seen = [], {}
    for ch in chapters:
        seen.setdefault(ch["section"], []).append(ch)
    for sec_id, chs in seen.items():
        sections.append((section_label(book, chs[0]["category"], chs), sec_id, chs[0]["has_part_cover"]))
    master = out_dir / "0000.md"
    if force or not master.exists():
        master.write_text(master_markdown(book, cfg["tl"], sections), "utf-8")
    print(f"{book}: {len(chapters)} chapters -> {out_dir.relative_to(ROOT)} ({len(sections)} sections)")
    return chapters


SAMPLE_NOTICE = (
    "?> **Sample translation.** This placeholder copies the default translation so the translation "
    "switcher can be tested. Replace `chapters/{book}/sample/` with a real translation."
)


def make_sample_tl(book: str, count: int, force: bool) -> None:
    """A dummy second translation: the first `count` chapters of the default TL with a notice."""
    src_dir = CHAPTERS_OUT / book / BOOKS[book]["tl"]
    out_dir = CHAPTERS_OUT / book / "sample"
    if out_dir.exists() and not force:
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in src_dir.glob("*.md") if p.name != "0000.md")[:count]
    sections, covered = {}, set()
    for p in files:
        text = p.read_text("utf-8")
        fm_end = text.index("\n---\n", 4) + 5
        head, body = text[:fm_end], text[fm_end:]
        # Notice right after the chapter heading
        body = re.sub(r"^(## .*\n)", lambda m: m.group(1) + "\n" + SAMPLE_NOTICE.format(book=book) + "\n", body, count=1, flags=re.M)
        (out_dir / p.name).write_text(head + body, "utf-8")
        sec = re.search(r'^section: "?([^"\n]+)"?$', head, re.M).group(1)
        cat = re.search(r'^category: "?([^"\n]+)"?$', head, re.M).group(1)
        if sec not in sections and 'fetchpriority="high"' in text:
            covered.add(sec)
        sections.setdefault(sec, cat)
    master = master_markdown(book, "sample", [(f"{cat} (Sample)", sec, sec in covered) for sec, cat in sections.items()])
    (out_dir / "0000.md").write_text(master, "utf-8")
    print(f"{book}: sample translation with {len(files)} chapters -> {out_dir.relative_to(ROOT)}")


def apply_image_moves(plan: ImagePlan, extra: dict[str, str], use_git: bool) -> None:
    moves = {plan.files[k]: IMAGES_OUT / v for k, v in plan.moves.items()}
    moves.update({Path(k): IMAGES_OUT / v for k, v in extra.items()})
    for src, dest in moves.items():
        if not src.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        if use_git:
            r = subprocess.run(["git", "mv", "-k", str(src), str(dest)], cwd=ROOT, capture_output=True, text=True)
            if src.exists():  # untracked file: plain move
                shutil.move(str(src), str(dest))
        else:
            shutil.move(str(src), str(dest))
    print(f"Moved {len(moves)} images into {IMAGES_OUT.relative_to(ROOT)}/")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", default="chapters", help="folder holding the legacy orv/, cont/ and side/ .txt folders")
    ap.add_argument("--images", default="website/assets/images", help="legacy image folder")
    ap.add_argument("--meta", default="website/meta", help="legacy meta folder (discussion numbers)")
    ap.add_argument("--force", action="store_true", help="overwrite existing Markdown files")
    ap.add_argument("--apply-images", action="store_true", help="move the referenced images into images/")
    ap.add_argument("--sample", action="store_true", help="also write the dummy 'sample' translations")
    ap.add_argument("--git", action="store_true", help="use 'git mv' for image moves")
    args = ap.parse_args()

    src_root, meta_dir = (ROOT / args.src), (ROOT / args.meta)
    plan = ImagePlan(ROOT / args.images)
    report: dict[str, list[str]] = {}
    for book in BOOKS:
        if (src_root / BOOKS[book]["src"]).exists():
            convert_book(book, src_root, meta_dir, plan, args.force, report)
    if args.sample:
        make_sample_tl("orv", 10, args.force)
        make_sample_tl("cont", 5, args.force)

    unreferenced = sorted(set(plan.files) - set(plan.moves))
    if args.apply_images:
        extra = {}
        for name in unreferenced:
            # Alternate versions of chapter art: web-only gallery art (images/misc/)
            extra[str(plan.files[name])] = f"misc/{Path(name).stem.replace(' ', '_')}{Path(name).suffix.lower()}"
        apply_image_moves(plan, extra, args.git)
    (ROOT / "temp").mkdir(exist_ok=True)
    (ROOT / "temp" / "txt_to_md_report.json").write_text(
        json.dumps({"notes": report, "image_moves": plan.moves, "unreferenced": unreferenced}, indent=2, ensure_ascii=False), "utf-8"
    )
    print(f"{len(report)} chapters with notes; {len(plan.moves)} images mapped; {len(unreferenced)} unreferenced. Report: temp/txt_to_md_report.json")


if __name__ == "__main__":
    sys.exit(main())
