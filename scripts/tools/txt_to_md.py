"""One-off converter: legacy `.txt` chapters (custom tag format) -> ORV Markdown.

Produces the *development dummy* translations:
  chapters/{book}/tl-a/NNNN.md   every chapter, converted 1:1 from the legacy text
  chapters/{book}/tl-b/NNNN.md   a partial copy (every 3rd chapter + a few ranges) so
                                 gaps, fallbacks and the auto-TL can be tested

and copies every illustration a chapter references into images/{book}/ with a clean,
URL-safe name (scripts/optimize_images.py turns them into WebP afterwards).

Usage:  python scripts/tools/txt_to_md.py [--legacy-root DIR]

The legacy files are read from the working tree (chapters/{orv,cont,side}/*.txt,
website/assets/images, website/meta/*.json). Nothing legacy is modified or deleted.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BOOKS = {
    # book id -> (legacy chapter dir, filename -> chapter number)
    "orv": ("chapters/orv", lambda name: int(name.removeprefix("chap_"))),
    "cont": ("chapters/cont", int),
    "side": ("chapters/side", int),
}

# Sections (EPUB volumes / TOC groups). Ranges are inclusive chapter numbers.
SECTIONS = {
    "orv": [
        ("part1", 1, 188),
        ("part2", 189, 284),
        ("part3", 285, 372),
        ("part4", 373, 486),
        ("part5", 487, 516),
        ("epilogue", 517, 551),
    ],
    "cont": [("part6", 553, 794), ("part7", 795, 99999)],
    "side": [("oneshots", 1, 99999)],
}

TAG_CLASS = {"<!>": "system", "<@>": "constellation", "<#>": "outergod", "<&>": "quote", "<?>": "notice"}
PREFIX = {"system": "!!", "constellation": "@@", "outergod": "%%", "notice": "??"}

IMG_RE = re.compile(r"^\[(.*?)\]\[(.*?)\]$")


# --------------------------------------------------------------------------- escaping

def escape_inline(text: str) -> str:
    """Escape characters Pandoc markdown would otherwise interpret mid-line.

    Brackets and `<` stay readable: build_web.py runs Pandoc with raw HTML, citations,
    TeX math and sub/superscript disabled, so `[System message]` and `<Kim Dokja's
    Company>` are plain text."""
    text = text.replace("\\", "\\\\")
    for ch in "*`":
        text = text.replace(ch, "\\" + ch)
    return text


LEADING_RE = re.compile(
    r"^(?:#|>|\[[^\]]*\]:|\[\^|[-+*](?=\s)|\d+[.)](?=\s)|:::|!!|\?\?|%%|@@|\||[-=_*]{3,}\s*$|~~~|```)"
)


def escape_line(text: str) -> str:
    text = escape_inline(text.strip())
    if LEADING_RE.match(text):
        text = "\\" + text
    return text


# --------------------------------------------------------------------------- images

def clean_image_name(filename: str, taken: set) -> str:
    stem = Path(filename).stem
    ext = Path(filename).suffix.lower() or ".jpg"
    clean = re.sub(r"[^a-z0-9]+", "_", stem.lower()).strip("_")[:64] or "img"
    candidate, n = clean, 2
    while candidate in taken:
        candidate = f"{clean[:60]}_{n}"
        n += 1
    taken.add(candidate)
    return candidate + ext


def glob_escape(s: str) -> str:
    return re.sub(r"([*?\[])", r"[\1]", s)


class ImageMover:
    def __init__(self, src_dir: Path, dest_root: Path):
        self.src_dir = src_dir
        self.dest_root = dest_root
        self.names: dict[tuple[str, str], str] = {}
        self.taken: dict[str, set] = {}
        self.missing: list[str] = []

    def place(self, book: str, filename: str) -> str:
        """Copy an illustration into images/{book}/ and return its markdown path."""
        key = (book, filename)
        if key not in self.names:
            new = clean_image_name(filename, self.taken.setdefault(book, set()))
            src = self.src_dir / filename
            if not src.exists():  # chapters sometimes say .jpeg for a .jpg (or vice versa)
                alts = sorted(self.src_dir.glob(glob_escape(Path(filename).stem) + ".*"))
                if alts:
                    src = alts[0]
                    new = Path(new).stem + src.suffix.lower()
            dest = self.dest_root / book / new
            if src.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists():
                    shutil.copy2(src, dest)
            else:
                self.missing.append(filename)
            self.names[key] = new
        # optimize_images.py converts to .webp; build_web.py also maps any ext -> .webp
        return f"../../../images/{book}/{Path(self.names[key]).stem}.webp"


# --------------------------------------------------------------------------- conversion

def classify(line: str):
    for tag, cls in TAG_CLASS.items():
        if line.startswith(tag):
            return cls, line[len(tag):].strip()
    return None, line


def split_br(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"<br\s*/?>", text) if p.strip()]


def emit_block(cls: str, lines: list[str]) -> str:
    parts = [p for line in lines for p in split_br(line)]
    if not parts:
        return ""
    if len(parts) == 1:
        if cls == "quote":
            return "> " + escape_inline(parts[0])
        return f"{PREFIX[cls]} " + escape_inline(parts[0])
    body = "\n".join(escape_line(p) for p in parts)
    return f"::: {cls}\n{body}\n:::"


def emit_window(lines: list[str]) -> str:
    lines = [classify(l)[1] for l in lines if l.strip()]
    out = []
    if lines and re.fullmatch(r"\[.*\]", lines[0]):
        out.append("# " + escape_inline(lines.pop(0)))
    for line in lines:
        for part in split_br(line):
            out.append(escape_line(part))
    return "::: window\n" + "\n".join(out) + "\n:::"


def convert_body(lines: list[str], book: str, images: ImageMover) -> str:
    blocks: list[str] = []
    i = 0
    while i < len(lines):
        raw = lines[i].rstrip("\n")
        line = raw.strip()
        if not line or line == "<br>":
            i += 1
            continue

        if line == "+":  # system window
            j = i + 1
            while j < len(lines) and lines[j].strip() != "+":
                j += 1
            blocks.append(emit_window([l.strip() for l in lines[i + 1:j]]))
            i = j + 1
            continue

        if line in ("***", "* * *"):
            blocks.append("***")
            i += 1
            continue

        if line.startswith("<img>") or line.startswith("<cover>"):
            is_cover = line.startswith("<cover>")
            m = IMG_RE.match(line.split(">", 1)[1].strip())
            if m:
                alt = m.group(2).strip() or ("Cover" if is_cover else "")
                path = images.place(book, m.group(1).strip())
                attrs = "{.cover}" if is_cover else ""
                blocks.append(f"![{escape_inline(alt)}]({path}){attrs}")
            i += 1
            continue

        cls, text = classify(line)
        if cls:
            run = [text]
            j = i + 1
            while j < len(lines):
                nxt = lines[j].strip()
                ncls, ntext = classify(nxt)
                if ncls != cls:
                    break
                run.append(ntext)
                j += 1
            blocks.append(emit_block(cls, run))
            i = j
            continue

        parts = split_br(line) or [line]
        blocks.append("\\\n".join(escape_line(p) for p in parts))
        i += 1

    return "\n\n".join(b for b in blocks if b) + "\n"


TITLE_PATTERNS = {
    # "Ch 12: Ep. 3 – Something, II"  -> ("Ep. 3 – Something, II", "Episode 3")
    "orv": re.compile(r"^Ch\s*\d+\s*:\s*(?P<title>.+)$"),
    # "1000 Episode 60 Star Fragments (8)" -> title without the leading number
    "cont": re.compile(r"^\d+\s+(?P<title>.+)$"),
    "side": re.compile(r"^(?P<title>.+)$"),
}


def parse_title(book: str, raw: str):
    m = TITLE_PATTERNS[book].match(raw.strip())
    title = (m.group("title") if m else raw).strip()
    ep = re.search(r"\b(?:Ep\.|Episode)\s*(\d+)", title)
    if ep:
        category = f"Episode {int(ep.group(1))}"
    elif re.search(r"epilogue", title, re.I):
        category = "Epilogue"
    elif re.search(r"prologue", title, re.I):
        category = "Prologue"
    elif book == "side":
        category = "One Shot"
    else:
        category = "Extra"
    return title, category


def section_for(book: str, n: int) -> str:
    for sid, lo, hi in SECTIONS[book]:
        if lo <= n <= hi:
            return sid
    return SECTIONS[book][-1][0]


def yaml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def chapter_md(meta: dict, body: str) -> str:
    fm = "\n".join(f"{k}: {yaml_str(v) if isinstance(v, str) else v}" for k, v in meta.items())
    return f"---\n{fm}\n---\n\n## {meta['title']}\n\n{body}"


def tl_b_has(book: str, n: int, pos: int) -> bool:
    """Deterministic partial coverage for the dummy second translation."""
    if book == "side":
        return False
    if book == "orv":
        return n <= 30 or pos % 3 == 0
    return n <= 600 or pos % 4 == 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legacy-root", default=str(ROOT), help="repo root holding the legacy files")
    args = ap.parse_args()
    legacy = Path(args.legacy_root)

    images = ImageMover(legacy / "website/assets/images", ROOT / "images")
    totals = {}

    for book, (rel_dir, number_of) in BOOKS.items():
        src_dir = legacy / rel_dir
        files = sorted(src_dir.glob("*.txt"), key=lambda p: number_of(p.stem))
        if not files:
            print(f"!! no legacy chapters in {src_dir}", file=sys.stderr)
            continue

        meta_path = legacy / f"website/meta/{book}.json"
        discussions = {}
        if meta_path.exists():
            for item in json.loads(meta_path.read_text(encoding="utf-8")):
                discussions[int(item["index"]) + 1] = item.get("discussion")

        out_a = ROOT / "chapters" / book / "tl-a"
        out_b = ROOT / "chapters" / book / "tl-b"
        count_a = count_b = 0

        for pos, path in enumerate(files):
            n = number_of(path.stem)
            lines = path.read_text(encoding="utf-8").splitlines()
            if not lines or not lines[0].startswith("<title>"):
                print(f"!! {path}: first line is not <title>", file=sys.stderr)
                continue
            title, category = parse_title(book, lines[0][len("<title>"):])
            body = convert_body(lines[1:], book, images)
            meta = {
                "slug": n,
                "index": pos + 1,
                "title": title,
                "category": category,
                "section": section_for(book, n),
            }
            if discussions.get(n) is not None:
                meta["discussion"] = discussions[n]

            out_a.mkdir(parents=True, exist_ok=True)
            (out_a / f"{n:04d}.md").write_text(chapter_md(meta, body), encoding="utf-8")
            count_a += 1

            if tl_b_has(book, n, pos):
                out_b.mkdir(parents=True, exist_ok=True)
                note = "?? Dummy text for translation B (development placeholder).\n\n"
                (out_b / f"{n:04d}.md").write_text(chapter_md(meta, note + body), encoding="utf-8")
                count_b += 1

        totals[book] = (count_a, count_b)

    for book, (a, b) in totals.items():
        print(f"{book}: tl-a {a} chapters, tl-b {b} chapters")
    placed = len(images.names)
    print(f"images: {placed} referenced, {len(images.missing)} missing")
    for name in images.missing:
        print(f"   missing: {name}", file=sys.stderr)


if __name__ == "__main__":
    main()
