import os
import re
import asyncio
import json
import hashlib
import html as html_lib
import shutil
import imagesize
from pathlib import Path
import frontmatter
from build_gallery import build_gallery

# --- CONFIGURATION ---

# Every chapters/<book>/<tl>/ folder with a 0000.md master file is built.
CHAPTERS_ROOT = Path("chapters")

# Master images (source of truth for sizes and cache-busting hashes)
IMG_SOURCE_DIR = Path("images")
# Served copy of images/ (kept in sync by this script, gitignored)
IMG_STATIC_DIR = Path("website/static/assets/images")

# The URL path the browser will use to fetch images
IMG_PUBLIC_PREFIX = "/assets/images"

# Chapter bodies are emitted as plain HTML fragments (not Svelte components).
# The SvelteKit route at src/routes/(reader)/read/[book]/[tl]/[slug] reads them.
CONTENT_ROOT = Path("website/content")
# md-sha -> raw pandoc HTML. Lets unchanged chapters skip pandoc entirely.
CACHE_PATH = CONTENT_ROOT / ".cache.json"
# Bump when the pandoc invocation or post-processing changes, to invalidate the cache.
CACHE_VERSION = "orv-3"

# ORV markers (!> @> #> &> ?>) and ::: blocks, see scripts/assets/orv.lua
LUA_FILTER = Path("scripts/assets/orv.lua")
PANDOC_FROM = "markdown-citations-tex_math_dollars-raw_tex-definition_lists-example_lists"

META_OUTPUT_PATH = Path("website/src/lib/meta.json")
# Books, translations and their chapter counts, for the book, download and reader pages.
LIBRARY_OUTPUT_PATH = Path("website/src/lib/library.json")
# Slim per-TOC lists (slug/title/category only) that the reader loads lazily.
TOC_OUTPUT_DIR = Path("website/src/lib/generated")
# Cloudflare Pages redirects from the old static site's URLs.
REDIRECTS_PATH = Path("website/static/_redirects")

MAX_CONCURRENT_TASKS = 75
semaphore = asyncio.Semaphore(MAX_CONCURRENT_TASKS)

completed_count = 0

# --- LOGGING HELPERS ---


def gh_log(message):
    print(message)


def gh_group(title):
    print(f"::group::{title}")


def gh_endgroup():
    print("::endgroup::")


# --- IMAGES ---

_image_version_cache = {}


def image_version(path):
    """First 8 hex chars of the file's sha1. Appended as ?v= so a re-optimised
    image gets a new URL and can be cached as immutable."""
    key = str(path)
    if key not in _image_version_cache:
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 16), b""):
                h.update(chunk)
        _image_version_cache[key] = h.hexdigest()[:8]
    return _image_version_cache[key]


def resolve_image(relative_part):
    """Path under images/ for a chapter image reference. A WebP twin wins, so images
    converted by scripts/optimize_images.py are picked up before the chapters are edited."""
    rel = Path(relative_part)
    webp = rel.with_suffix(".webp")
    if (IMG_SOURCE_DIR / webp).exists():
        return webp
    return rel


def process_html_images(html_content):
    """
    Finds img tags, preserves subfolder structure after 'images/',
    reads dimensions, injects width/height and a content-hash version query.
    """

    def replacer(match):
        full_tag = match.group(0)

        src_match = re.search(r'src=["\'](.*?)["\']', full_tag)
        if not src_match:
            return full_tag  # Skip malformed tags

        old_path = html_lib.unescape(src_match.group(1))
        if re.match(r"^(https?:)?//", old_path):
            return full_tag  # external image

        # Logic: If path is `../../../images/sub/folder/img.jpg`, we want `sub/folder/img.jpg`
        normalized_path = old_path.replace("\\", "/")
        if "/images/" in normalized_path:
            relative_part = normalized_path.split("/images/")[-1]
        elif "images/" in normalized_path:
            relative_part = normalized_path.split("images/")[-1]
        else:
            relative_part = Path(old_path).name

        rel_path_obj = resolve_image(re.sub(r"/{2,}", "/", relative_part))
        local_file_path = IMG_SOURCE_DIR / rel_path_obj

        width_attr = ""
        height_attr = ""
        version_query = ""

        if local_file_path.exists():
            try:
                w, h = imagesize.get(local_file_path)
                width_attr = f' width="{w}"'
                height_attr = f' height="{h}"'
            except Exception as e:
                gh_log(f"::warning::Failed to read image size for {local_file_path}: {e}")
            version_query = f"?v={image_version(local_file_path)}"
        else:
            gh_log(f"::warning::Image not found at expected path: {local_file_path}")

        # Construct New Web URL (forward slashes, spaces and the like percent-encoded)
        from urllib.parse import quote

        new_src = f"{IMG_PUBLIC_PREFIX}/{quote(rel_path_obj.as_posix())}{version_query}"
        new_tag = re.sub(r'src=["\'].*?["\']', f'src="{new_src}"', full_tag)

        # Chapter illustrations are below the fold for most readers, so defer them
        # unless the source already sets a loading policy.
        lazy_attrs = ""
        if "loading=" not in new_tag and "fetchpriority" not in new_tag:
            lazy_attrs = ' loading="lazy" decoding="async"'
        extra_attrs = f"{width_attr}{height_attr}{lazy_attrs}"

        if new_tag.endswith("/>"):
            new_tag = new_tag[:-2].rstrip() + f"{extra_attrs} />"
        else:
            new_tag = new_tag[:-1] + f"{extra_attrs}>"

        return new_tag

    return re.sub(r"<img\s+[^>]*?>", replacer, html_content, flags=re.DOTALL)


def sync_static_images():
    """Mirror images/ into website/static/assets/images/ (copy new or changed files,
    remove files that are gone), so `npm run dev` and the build serve the same tree."""
    if not IMG_SOURCE_DIR.exists():
        return
    copied = removed = 0
    keep = set()
    for src in IMG_SOURCE_DIR.rglob("*"):
        if not src.is_file() or src.suffix.lower() in {".json", ".md"}:
            continue
        rel = src.relative_to(IMG_SOURCE_DIR)
        dest = IMG_STATIC_DIR / rel
        keep.add(dest.resolve())
        s = src.stat()
        if dest.exists():
            d = dest.stat()
            if d.st_size == s.st_size and int(d.st_mtime) >= int(s.st_mtime):
                continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        copied += 1
    if IMG_STATIC_DIR.exists():
        for dest in IMG_STATIC_DIR.rglob("*"):
            if dest.is_file() and dest.resolve() not in keep:
                dest.unlink()
                removed += 1
    gh_log(f"Images: {copied} copied, {removed} removed ({len(keep)} served from {IMG_STATIC_DIR})")


# --- CHAPTERS ---


def markdown_key(content):
    return hashlib.sha256(f"{CACHE_VERSION}\n{content}".encode("utf-8")).hexdigest()


async def render_markdown(content, title):
    """Run pandoc on one chapter body and return the raw HTML."""
    async with semaphore:
        process = await asyncio.create_subprocess_exec(
            "pandoc",
            "-f",
            PANDOC_FROM,
            "-t",
            "html",
            "--lua-filter",
            str(LUA_FILTER),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await process.communicate(input=content.encode("utf-8"))

        if stderr:
            gh_log(f"Pandoc Error for {title}: {stderr.decode()}")

        return stdout.decode("utf-8")


WORD_RX = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")


def count_words(html_content):
    """Words in the chapter text, counted like the old reader did."""
    text = re.sub(r"<(figure|figcaption)[^>]*>.*?</\1>", " ", html_content, flags=re.DOTALL)
    text = re.sub(r"<h[1-6][^>]*>.*?</h[1-6]>", " ", text, flags=re.DOTALL)
    text = html_lib.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"(\d),(?=\d)", r"\1", text)
    return len(WORD_RX.findall(text))


async def build_chapter(task, cache, new_cache, total_tasks):
    global completed_count

    key = markdown_key(task["content"])
    raw_html = cache.get(key)
    if raw_html is None:
        raw_html = await render_markdown(task["content"], task["title"])
    new_cache[key] = raw_html

    html_content = process_html_images(raw_html)
    words = count_words(raw_html)
    task["entry"]["words"] = words
    # "3,412 words · ~12 min read" under the chapter title, as on the old reader
    minutes = max(1, -(-words // 300))
    html_content = html_content.replace(
        "</h1>", f'</h1>\n<p class="orv_wordcount">{words:,} words · ~{minutes} min read</p>', 1
    )

    # Only rewrite when content changed so unchanged fragments keep their mtime
    output_file = task["dest"]
    existing = None
    if output_file.exists():
        with open(output_file, "r", encoding="utf-8") as f:
            existing = f.read()
    if existing != html_content:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

    completed_count += 1
    if completed_count % 100 == 0 or completed_count == total_tasks:
        gh_log(f"Progress: [{completed_count}/{total_tasks}]")


def load_json(path, label):
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        gh_log(f"::warning::Failed to load previous {label}: {e}")
        return None


def prune_files(root, keep, pattern):
    """Delete files under root matching pattern that are not in keep."""
    pruned = 0
    if not root.exists():
        return pruned
    for path in root.rglob(pattern):
        if path.is_file() and path.resolve() not in keep:
            path.unlink()
            pruned += 1
    return pruned


def default_tl(tls):
    """The translation a book opens in: the one marked metaDefault, else the longest."""
    marked = [tl for tl, info in tls.items() if info.get("default")]
    if marked:
        return marked[0]
    return max(tls, key=lambda tl: (tls[tl]["chapters"], tl))


def write_redirects(library, meta_map):
    """Old static-site URLs (/stories/orv/read/ch_12) -> new reader URLs."""
    lines = [
        "# Generated by scripts/build_web.py: old orv.pages.dev URLs -> new pages",
        "/stories /book/ 301",
        "/stories/ /book/ 301",
        "/stories/index.html /book/ 301",
        "/download.html /download/ 301",
        "/donate.html /donate/ 301",
        "/index.html / 301",
    ]
    for book, info in library.items():
        tl = info["defaultTl"]
        lines += [
            f"/stories/{book} /book/{book}/ 301",
            f"/stories/{book}/ /book/{book}/ 301",
            f"/stories/{book}/read /book/{book}/ 301",
            f"/stories/{book}/read/ /book/{book}/ 301",
        ]
        for i, entry in enumerate(meta_map[book][tl]):
            legacy = entry.get("legacy", entry["slug"])
            lines.append(f"/stories/{book}/read/ch_{legacy} /read/{book}/{tl}/{entry['slug']}/ 301")
    REDIRECTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    REDIRECTS_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    gh_log(f"Wrote {len(lines) - 1} redirects to {REDIRECTS_PATH}")


async def main():
    gh_group("Initialization")

    # Load existing discussion counts from meta.json so rebuilds don't wipe them
    existing_discussions = {}
    prev_meta = load_json(META_OUTPUT_PATH, "meta.json")
    if prev_meta:
        for b_id, tls in prev_meta.items():
            for tl_name, items in tls.items():
                for item in items:
                    if "discussions" in item and "slug" in item:
                        existing_discussions[(b_id, tl_name, str(item["slug"]))] = item["discussions"]

    cache = load_json(CACHE_PATH, "pandoc cache") or {}
    if not isinstance(cache, dict):
        cache = {}

    CONTENT_ROOT.mkdir(parents=True, exist_ok=True)
    TOC_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sync_static_images()

    tasks_data = []
    meta_map = {}
    library = {}
    toc_map = {}  # (book, tl) -> list of slim entries
    expected_fragments = set()

    gh_endgroup()

    gh_group("Indexing Chapters")

    masters = sorted(CHAPTERS_ROOT.glob("*/*/0000.md"))
    if not masters:
        gh_log(f"::error::No chapters/<book>/<tl>/0000.md files found")

    for master_path in masters:
        path = master_path.parent
        masterMD = frontmatter.load(master_path)
        bookID, bookTL = str(masterMD["metaBook"]), str(masterMD["metaTl"]).lower()
        if path.parts[-2:] != (bookID, bookTL):
            gh_log(f"::warning::{master_path}: metaBook/metaTl ({bookID}/{bookTL}) do not match the folder")

        meta_map.setdefault(bookID, {}).setdefault(bookTL, [])

        files = sorted(f for f in os.listdir(path) if f.endswith(".md") and f != "0000.md")
        gh_log(f"Found {len(files)} chapters for {bookID} ({bookTL})")

        for file in files:
            post = frontmatter.load(path / file)
            slug = post.metadata.get("slug")
            if not slug:
                gh_log(f"::warning::{path / file}: no slug, skipped")
                continue

            slug = str(slug)
            entry_meta = dict(post.metadata)
            disc_key = (bookID, bookTL, slug)
            if "discussions" not in entry_meta and disc_key in existing_discussions:
                entry_meta["discussions"] = existing_discussions[disc_key]
            meta_map[bookID][bookTL].append(entry_meta)

            dest = CONTENT_ROOT / bookID / bookTL / f"{slug}.html"
            expected_fragments.add(dest.resolve())

            # The chapter heading (##) becomes the page's <h1>, ### an <h2>
            content = re.sub(r"^#(#+)", r"\1", post.content, flags=re.MULTILINE)
            tasks_data.append(
                {
                    "content": content,
                    "title": post.metadata.get("title", "Unknown"),
                    "dest": dest,
                    "entry": entry_meta,
                }
            )

        meta_map[bookID][bookTL].sort(key=lambda x: int(x.get("index", 0)))

        contributors = masterMD.get("contributor") or []
        translator = next((c.get("text", "") for c in contributors if c.get("role") == "translator"), "")
        chapters = meta_map[bookID][bookTL]
        library.setdefault(bookID, {"tls": {}})["tls"][bookTL] = {
            "id": bookTL,
            "label": masterMD.get("metaTlLabel") or bookTL.upper(),
            "translator": translator,
            "description": masterMD.get("metaTlDescription", ""),
            "default": bool(masterMD.get("metaDefault", False)),
            "chapters": len(chapters),
            "first": str(chapters[0]["slug"]) if chapters else None,
            "last": str(chapters[-1]["slug"]) if chapters else None,
            # Release asset base name: <book>-<tl>.epub and <book>-<tl>-legacy.epub (build_epub.py)
            "epub": f"{bookID}-{bookTL}",
        }

    total = len(tasks_data)
    gh_endgroup()

    gh_group(f"Processing {total} Chapters")

    new_cache = {}
    await asyncio.gather(*(build_chapter(td, cache, new_cache, total) for td in tasks_data))

    # Keep only the entries used by this run, so the cache never grows unbounded
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(new_cache, f, ensure_ascii=False)

    gh_endgroup()

    gh_group("Writing indexes")

    # Prune fragments for chapters that no longer exist
    pruned = prune_files(CONTENT_ROOT, expected_fragments, "*.html")
    if pruned:
        gh_log(f"Pruned {pruned} stale chapter fragments.")

    for book_id, tls in meta_map.items():
        for book_tl, entries in tls.items():
            toc_map[(book_id, book_tl)] = [
                {
                    "slug": str(e["slug"]),
                    "title": e.get("title", ""),
                    "category": e.get("category", ""),
                }
                for e in entries
                if e.get("slug")
            ]
            info = library[book_id]["tls"][book_tl]
            info["words"] = sum(int(e.get("words", 0)) for e in entries)

    for book_id, info in library.items():
        info["defaultTl"] = default_tl(info["tls"])
        # Default translation first, then the rest by name
        order = [info["defaultTl"]] + sorted(t for t in info["tls"] if t != info["defaultTl"])
        info["tls"] = {t: info["tls"][t] for t in order}
        meta_map[book_id] = {t: meta_map[book_id][t] for t in order}

    # Save Meta JSON (server-side use only: chapter index, discussion counts)
    with open(META_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(meta_map, f, indent=2, ensure_ascii=False)

    with open(LIBRARY_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(library, f, indent=2, ensure_ascii=False)

    # Save slim TOC JSON per book/tl
    expected_toc = set()
    for (book_id, book_tl), entries in toc_map.items():
        toc_path = TOC_OUTPUT_DIR / f"toc-{book_id}-{book_tl}.json"
        expected_toc.add(toc_path.resolve())
        with open(toc_path, "w", encoding="utf-8") as f:
            json.dump(entries, f, separators=(",", ":"), ensure_ascii=False)
    for stale in TOC_OUTPUT_DIR.glob("toc-*.json"):
        if stale.resolve() not in expected_toc:
            stale.unlink()

    write_redirects(library, meta_map)

    # Generate Gallery Index JSON
    build_gallery()

    gh_endgroup()
    cache_hits = sum(1 for k in new_cache if k in cache)
    gh_log(
        f"Build Complete. Pandoc cache hits: {cache_hits}/{len(new_cache)} unique "
        f"bodies ({total} chapters)"
    )


if __name__ == "__main__":
    asyncio.run(main())
