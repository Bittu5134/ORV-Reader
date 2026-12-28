"""Build the website's content layer from chapters/ (ported from Lotm-Reader).

  chapters/{book}/book.yml           book info + sections
  chapters/{book}/auto.yml           optional auto-TL overrides  {lang: {slug: tl}}
  chapters/{book}/{tl}/0000.md       TL manifest (name, lang, priority, ... + EPUB front matter)
  chapters/{book}/{tl}/NNNN.md       chapters

Outputs (all generated, gitignored):
  website/content/{book}/{tl}/{slug}.html   chapter body fragments (Pandoc + scripts/filters/orv.lua)
  website/src/_data/books.json              catalogue: books, TLs, chapters, auto-TL picks
  website/content/.cache.json               md-sha -> Pandoc HTML, so unchanged chapters skip Pandoc

Run from the repo root:  python scripts/build_web.py
"""

import asyncio
import hashlib
import json
import os
import re
from pathlib import Path

import frontmatter
import imagesize
import yaml

from build_gallery import main as build_gallery

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)

CHAPTERS_ROOT = Path("chapters")
IMG_STORAGE_DIR = Path("images")  # optimised WebP masters; copied to /assets/images by Eleventy
IMG_PUBLIC_PREFIX = "/assets/images"
CONTENT_ROOT = Path("website/content")
CACHE_PATH = CONTENT_ROOT / ".cache.json"
BOOKS_OUTPUT_PATH = Path("website/src/_data/books.json")
LUA_FILTER = Path("scripts/filters/orv.lua")

PANDOC_FORMAT = "markdown-citations-tex_math_dollars-raw_html-raw_tex-subscript-superscript"
# Bump when the pandoc invocation or post-processing changes. The filter's hash is mixed in too.
CACHE_VERSION = "2"

MAX_CONCURRENT_TASKS = min(32, (os.cpu_count() or 4) * 4)
semaphore = asyncio.Semaphore(MAX_CONCURRENT_TASKS)
completed = 0
warnings = 0


def gh_log(msg):
    print(msg, flush=True)


def warn(msg):
    global warnings
    warnings += 1
    gh_log(f"::warning::{msg}")


def gh_group(title):
    print(f"::group::{title}", flush=True)


def gh_endgroup():
    print("::endgroup::", flush=True)


# --------------------------------------------------------------------------- images

_image_versions = {}


def image_version(path: Path) -> str:
    """First 8 hex of the file's sha1, appended as ?v= so images can be cached immutable."""
    key = str(path)
    if key not in _image_versions:
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 16), b""):
                h.update(chunk)
        _image_versions[key] = h.hexdigest()[:8]
    return _image_versions[key]


IMG_TAG_RE = re.compile(r"<img\s+[^>]*?>", re.DOTALL)
SRC_RE = re.compile(r'src=["\'](.*?)["\']')


def process_html_images(html: str, first_image_eager: bool = True) -> str:
    """Rewrite ../../../images/x/y.ext -> /assets/images/x/y.webp?v=hash with width/height.

    The first image of a chapter (usually the part cover) is fetched eagerly with high
    priority; every other illustration is lazy-loaded."""
    seen = {"n": 0}

    def replacer(m):
        tag = m.group(0)
        src_m = SRC_RE.search(tag)
        if not src_m:
            return tag
        old = src_m.group(1).replace("\\", "/")
        rel = old.split("images/", 1)[-1] if "images/" in old else Path(old).name
        rel_path = Path(rel).with_suffix(".webp")
        local = IMG_STORAGE_DIR / rel_path
        if not local.exists():  # not optimised yet: fall back to whatever master exists
            alts = sorted(local.parent.glob(local.stem + ".*")) if local.parent.exists() else []
            if alts:
                rel_path, local = Path(rel).with_suffix(alts[0].suffix), alts[0]
        size = ""
        version = ""
        if local.exists():
            try:
                w, h = imagesize.get(local)
                if w > 0 and h > 0:
                    size = f' width="{w}" height="{h}"'
            except Exception as e:  # pragma: no cover
                warn(f"cannot size {local}: {e}")
            version = f"?v={image_version(local)}"
        else:
            warn(f"image not found: {local}")
        new_src = f"{IMG_PUBLIC_PREFIX}/{rel_path.as_posix()}{version}"
        tag = SRC_RE.sub(f'src="{new_src}"', tag, count=1)
        if "loading=" not in tag:
            seen["n"] += 1
            if seen["n"] == 1 and first_image_eager:
                extra = ' decoding="async" fetchpriority="high"'
            else:
                extra = ' loading="lazy" decoding="async"'
            size += extra
        return tag[:-2].rstrip() + size + " />" if tag.endswith("/>") else tag[:-1] + size + ">"

    return IMG_TAG_RE.sub(replacer, html)


# --------------------------------------------------------------------------- pandoc

def filter_hash() -> str:
    return hashlib.sha256(LUA_FILTER.read_bytes()).hexdigest()[:12]


def markdown_key(content: str, fh: str) -> str:
    return hashlib.sha256(f"{CACHE_VERSION}|{fh}\n{content}".encode("utf-8")).hexdigest()


async def render_markdown(content: str, label: str) -> str:
    async with semaphore:
        proc = await asyncio.create_subprocess_exec(
            "pandoc", "-f", PANDOC_FORMAT, "-t", "html5", "--wrap=none",
            "--lua-filter", str(LUA_FILTER),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate(content.encode("utf-8"))
        if proc.returncode != 0 or err.strip():
            warn(f"pandoc [{label}]: {err.decode(errors='replace').strip()}")
        return out.decode("utf-8")


async def build_chapter(task, cache, new_cache, total, fh):
    global completed
    key = markdown_key(task["content"], fh)
    raw = cache.get(key)
    if raw is None:
        raw = await render_markdown(task["content"], task["label"])
    new_cache[key] = raw
    html = process_html_images(raw)

    dest: Path = task["dest"]
    if not dest.exists() or dest.read_text(encoding="utf-8") != html:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html, encoding="utf-8")

    completed += 1
    if completed % 250 == 0 or completed == total:
        gh_log(f"Progress: [{completed}/{total}]")


# --------------------------------------------------------------------------- catalogue

def load_yaml(path: Path, default=None):
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or default


def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def resolve_auto(book_id, tls, chapters, overrides):
    """auto[lang][slug] = {"tl": id, "fallback": bool}

    1. a valid override in auto.yml   2. highest-priority TL of that language with the chapter
    3. otherwise the best TL of any language (flagged as a fallback)."""
    by_priority = sorted(tls.values(), key=lambda t: (t["priority"], t["id"]))
    langs = sorted({t["lang"] for t in by_priority})
    auto = {}
    for lang in langs:
        picks = {}
        lang_over = {str(k): v for k, v in (overrides.get(lang) or {}).items()}
        for ch in chapters:
            slug, has = ch["slug"], ch["tls"]
            choice, fallback = None, False
            want = lang_over.get(slug)
            if want:
                if want in has:
                    choice = want
                else:
                    warn(f"{book_id}/auto.yml: chapter {slug} -> '{want}' but that TL lacks it")
            if not choice:
                choice = next((t["id"] for t in by_priority if t["lang"] == lang and t["id"] in has), None)
            if not choice:
                choice = next((t["id"] for t in by_priority if t["id"] in has), None)
                fallback = True
            picks[slug] = {"tl": choice, "fallback": fallback}
        auto[lang] = picks
    return auto


def main():
    gh_group("Indexing chapters")
    fh = filter_hash()
    cache = load_json(CACHE_PATH, {}) or {}
    tasks, expected = [], set()
    catalogue = {"books": {}, "order": []}

    book_dirs = sorted(p for p in CHAPTERS_ROOT.iterdir() if (p / "book.yml").exists())
    for book_dir in book_dirs:
        info = load_yaml(book_dir / "book.yml", {})
        book_id = info.get("id", book_dir.name)
        overrides = load_yaml(book_dir / "auto.yml", {}) or {}

        tls = {}
        per_tl = {}
        for tl_dir in sorted(p for p in book_dir.iterdir() if p.is_dir()):
            manifest_path = tl_dir / "0000.md"
            if not manifest_path.exists():
                warn(f"skip {tl_dir}: no 0000.md")
                continue
            m = frontmatter.load(manifest_path).metadata
            tl_id = str(m.get("metaTl", tl_dir.name)).lower()
            tls[tl_id] = {
                "id": tl_id,
                "name": m.get("tlName", tl_id),
                "lang": m.get("lang", "en"),
                "langName": m.get("langName", "English"),
                "priority": int(m.get("priority", 99)),
                "translators": m.get("translators", []),
                "status": m.get("tlStatus", "ongoing"),
                "description": m.get("tlDescription", ""),
                "count": 0,
            }
            files = sorted(f for f in tl_dir.glob("*.md") if f.name != "0000.md")
            entries = []
            for f in files:
                post = frontmatter.load(f)
                meta = post.metadata
                if meta.get("slug") is None:
                    warn(f"{f}: missing slug")
                    continue
                slug = str(meta["slug"])
                # "## Title" in the source (kept for EPUB TOC depth) -> h1 on the web
                body = re.sub(r"^#(#+)", r"\1", post.content, flags=re.MULTILINE)
                dest = CONTENT_ROOT / book_id / tl_id / f"{slug}.html"
                expected.add(dest.resolve())
                tasks.append({"content": body, "label": f"{book_id}/{tl_id}/{slug}", "dest": dest})
                entries.append({
                    "slug": slug,
                    "index": int(meta.get("index", 0)),
                    "title": str(meta.get("title", "")),
                    "category": str(meta.get("category", "")),
                    "section": str(meta.get("section", "")),
                    "discussion": meta.get("discussion"),
                    "words": len(post.content.split()),
                    "path": f.as_posix(),
                })
            tls[tl_id]["count"] = len(entries)
            per_tl[tl_id] = {e["slug"]: e for e in entries}
            gh_log(f"{book_id}/{tl_id}: {len(entries)} chapters")

        # Union of chapters across TLs, ordered by the best TL's index
        merged = {}
        for tl_id in sorted(tls, key=lambda t: (tls[t]["priority"], t)):
            for slug, e in per_tl[tl_id].items():
                ch = merged.setdefault(slug, {
                    "slug": slug, "index": e["index"], "category": e["category"],
                    "section": e["section"], "discussion": e["discussion"], "tls": {},
                })
                if ch["discussion"] is None and e["discussion"] is not None:
                    ch["discussion"] = e["discussion"]
                ch["tls"][tl_id] = {"title": e["title"], "words": e["words"], "path": e["path"]}
        chapters = sorted(merged.values(), key=lambda c: (c["index"], int(c["slug"]) if c["slug"].isdigit() else 0))
        for i, ch in enumerate(chapters):
            ch["n"] = i  # position, for prev/next

        catalogue["books"][book_id] = {
            **{k: v for k, v in info.items() if k != "id"},
            "id": book_id,
            "defaultLang": info.get("defaultLang", "en"),
            "tls": tls,
            "chapters": chapters,
            "auto": resolve_auto(book_id, tls, chapters, overrides),
        }
        catalogue["order"].append(book_id)

    catalogue["order"].sort(key=lambda b: catalogue["books"][b].get("order", 99))

    # Prune fragments of chapters that no longer exist
    pruned = 0
    if CONTENT_ROOT.exists():
        for p in CONTENT_ROOT.rglob("*.html"):
            if p.resolve() not in expected:
                p.unlink()
                pruned += 1
    if pruned:
        gh_log(f"Pruned {pruned} stale fragments")

    BOOKS_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    BOOKS_OUTPUT_PATH.write_text(json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    gh_endgroup()

    gh_group(f"Rendering {len(tasks)} chapters")
    CONTENT_ROOT.mkdir(parents=True, exist_ok=True)
    new_cache = {}

    async def run_all():
        await asyncio.gather(*(build_chapter(t, cache, new_cache, len(tasks), fh) for t in tasks))

    asyncio.run(run_all())
    CACHE_PATH.write_text(json.dumps(new_cache, ensure_ascii=False), encoding="utf-8")
    gh_endgroup()

    gh_group("Gallery")
    build_gallery()
    gh_endgroup()

    hits = sum(1 for k in new_cache if k in cache)
    gh_log(f"Build complete: {len(tasks)} chapters, pandoc cache hits {hits}/{len(new_cache)}, {warnings} warning(s)")
    if warnings and os.environ.get("STRICT"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
