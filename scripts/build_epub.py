import datetime
import os
import re
import subprocess
import time
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

import shutil

import frontmatter
from PIL import Image

# Every translation of every book: chapters/<book>/<tl>/ with a 0000.md master file
paths = sorted(f"./{p.parent.as_posix()}/" for p in __import__("pathlib").Path("chapters").glob("*/*/0000.md"))
os.makedirs("./epub", exist_ok=True)

# ORV markers (!> @> #> &> ?>) and ::: blocks, shared with the website build
LUA_FILTER = "./scripts/assets/orv.lua"
PANDOC_FROM = "markdown-citations-tex_math_dollars-raw_tex-definition_lists-example_lists"

REPO_URL = "https://github.com/Bittu5134/ORV-Reader"
DISCORD_URL = "https://discord.gg/CZdNvKaNNr"

# Release asset names the old site linked to (releases/latest/download/<name>).
# The Standard edition of these translations is also written under the old name.
OLD_RELEASE_NAMES = {
    ("orv", "fan"): "orv_main.epub",
    ("cont", "mtl"): "orv_sequel.epub",
    ("side", "fan"): "orv_side.epub",
}
today = datetime.date.today().strftime("%B %d, %Y")

# Cache of transparent cutout image paths (auto-detected once per build)
_ALPHA_CACHE = {}


def is_cutout_image(abs_path):
    """Returns True if the image has a significant transparent cutout background (>=15% alpha)."""
    if abs_path in _ALPHA_CACHE:
        return _ALPHA_CACHE[abs_path]
    result = False
    if os.path.exists(abs_path):
        try:
            with Image.open(abs_path) as im:
                if "A" in im.mode:
                    small = im.getchannel("A")
                    if max(small.size) > 128:
                        small = small.resize((128, 128))
                    px = list(small.getdata())
                    result = (sum(1 for a in px if a < 200) / max(len(px), 1)) >= 0.15
        except Exception:
            result = False
    _ALPHA_CACHE[abs_path] = result
    return result


WEB_GALLERY_NOTE = (
    "Misc and non-canon artwork is not included in this EPUB. "
    "Browse it online at [orv.pages.dev/gallery](https://orv.pages.dev/gallery/)."
)


inline_img_rx = re.compile(r"(!\[[^\]]*\]\()[^)\s]*?\.\./\.\./\.\./images/([^)\s]*)(\))")


def _inline_img_repl(m, img_folder, img_format):
    rel = re.sub(r"/{2,}", "/", m.group(2))
    rel = re.sub(r"\.(jpe?g|png|webp)$", img_format, rel, flags=re.IGNORECASE)
    return f"{m.group(1)}{img_folder}/{rel}{m.group(3)}"


def normalize_and_annotate_images(md_text, src_img_root, img_folder, img_format):
    """
    Rewrites ../../../images/... URLs cleanly (collapsing double slashes),
    targets only image paths so prose isn't altered, adds:
      - `.plate-cutout` on transparent cutout sheets (dark-mode safe backing)
      - `.gallery-plate` on images inside `## Image Gallery` (1 plate per page)
    """
    out_lines = []
    in_gallery = False
    md_img_rx = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)(?:\{([^}]*)\})?$")

    for line in md_text.splitlines():
        s = line.strip()
        if s.startswith("## Image Gallery") or s.startswith("## Misc: Gallery"):
            in_gallery = True
            out_lines.append(line)
            out_lines.append("")
            out_lines.append(WEB_GALLERY_NOTE)
            out_lines.append("")
            continue
        if in_gallery and (s.startswith("# ") or s.startswith("## ")):
            in_gallery = False

        m = md_img_rx.match(s)
        if m:
            alt, url, attrs = m.group(1), m.group(2), m.group(3) or ""
            # Normalize accidental double slashes like vol_1//Miscellaneous/
            url_norm = re.sub(r"/{2,}", "/", url)
            if "../../../images" in url_norm:
                rel_after = url_norm.split("../../../images/", 1)[-1]
                src_abs = os.path.join(src_img_root, rel_after)
                new_url = f"{img_folder}/{rel_after}"
            else:
                src_abs = ""
                new_url = url_norm
            new_url = re.sub(r"\.(jpe?g|png|webp)$", img_format, new_url, flags=re.IGNORECASE)

            classes = attrs.split()
            if in_gallery and ".gallery-plate" not in classes:
                classes.append(".gallery-plate")
            if src_abs and is_cutout_image(src_abs) and ".plate-cutout" not in classes:
                classes.append(".plate-cutout")

            attr_str = f"{{{' '.join(classes)}}}" if classes else ""
            out_lines.append(f"![{alt}]({new_url}){attr_str}")
            continue

        # Markdown images that share a line with prose, e.g. "![alt](../../../images/x.webp) As Klein"
        # (the whole-line match above skips these, leaving a path that EPUBCheck rejects)
        if "../../../images" in line:
            line = inline_img_rx.sub(lambda mm: _inline_img_repl(mm, img_folder, img_format), line)

        # Fallback for inline HTML <img src="..."> tags
        if "<img" in line and "../../../images" in line:
            line = re.sub(r"/{2,}", "/", line)
            line = line.replace("../../../images", img_folder)
            line = re.sub(
                r'(<img[^>]+src="[^"]*)\.(jpe?g|png|webp)(")',
                rf"\1{img_format}\3",
                line,
            )
        out_lines.append(line)

    return "\n".join(out_lines)


def wrap_gallery_figures_and_volume_covers(epub_path, is_legacy):
    """
    Post-process generated XHTML inside the EPUB zip cleanly:
      1. Copy `.gallery-plate` class from <img> onto its parent <figure> so
         `page-break-before: always` applies cleanly on every e-reader.
      2. Upgrade volume titlepages (`epub:type="titlepage"`) to full-bleed
         centered SVG wrappers on EPUB 3 (`Default`) so covers fill any screen
         with zero clipping and zero blank overflow page.
    """
    tmp_path = epub_path + ".pp.tmp"
    with zipfile.ZipFile(epub_path, "r") as zin, zipfile.ZipFile(tmp_path, "w") as zout:
        # Read image dimensions once for SVG viewBox
        img_dims = {}
        for info in zin.infolist():
            if info.filename.startswith("EPUB/media/") and info.filename.lower().endswith((".webp", ".jpg", ".jpeg", ".png")):
                try:
                    import io
                    with Image.open(io.BytesIO(zin.read(info.filename))) as im:
                        img_dims[os.path.basename(info.filename)] = im.size
                except Exception:
                    pass

        # Write mimetype first, uncompressed, per OCF spec
        for info in zin.infolist():
            if info.filename == "mimetype":
                mi = zipfile.ZipInfo("mimetype")
                mi.compress_type = zipfile.ZIP_STORED
                zout.writestr(mi, zin.read("mimetype"))
                break

        # Track XHTML files where we injected inline <svg> so EPUB/content.opf declares properties="svg"
        svg_hrefs = set()
        opf_entry = None

        for info in zin.infolist():
            if info.filename == "mimetype":
                continue
            data = zin.read(info.filename)
            if info.filename == "EPUB/content.opf" and not is_legacy:
                opf_entry = (info, data)
                continue
            if info.filename.endswith(".xhtml") and info.filename.startswith("EPUB/text/"):
                txt = data.decode("utf-8")

                # 1. Promote img.gallery-plate onto enclosing <figure>
                txt = re.sub(
                    r"<figure>\s*(<img[^>]*class=\"[^\"]*gallery-plate[^\"]*\"[^>]*>)",
                    r'<figure class="gallery-plate">\n\1',
                    txt,
                )

                # 2. EPUB 3 full-bleed SVG volume titlepage cover
                if not is_legacy and 'epub:type="titlepage"' in txt:
                    m = re.search(
                        r'<(?:figure|p)>\s*<img[^>]*src="([^"]+)"[^>]*class="[^"]*hidden-caption[^"]*"[^>]*/?>\s*(?:<figcaption[^>]*>.*?</figcaption>\s*)?</(?:figure|p)>',
                        txt,
                        flags=re.DOTALL,
                    )
                    if not m:
                        m = re.search(
                            r'<(?:figure|p)>\s*<img[^>]*src="([^"]+)"[^>]*alt="Cover Image"[^>]*/?>\s*(?:<figcaption[^>]*>.*?</figcaption>\s*)?</(?:figure|p)>',
                            txt,
                            flags=re.DOTALL,
                        )
                    if m:
                        href = m.group(1)
                        w, h = img_dims.get(os.path.basename(href), (1414, 2000))
                        svg_block = (
                            f'<div class="vol-cover-wrap">'
                            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                            f'version="1.1" width="100%" height="100%" viewBox="0 0 {w} {h}" '
                            f'preserveAspectRatio="xMidYMid meet">'
                            f'<image width="{w}" height="{h}" xlink:href="{href}" href="{href}"/>'
                            f'</svg></div>'
                        )
                        txt = txt.replace(m.group(0), svg_block)
                        svg_hrefs.add(info.filename.removeprefix("EPUB/"))

                data = txt.encode("utf-8")

            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.external_attr = info.external_attr
            zi.compress_type = info.compress_type
            zout.writestr(zi, data)

        # Update EPUB/content.opf manifest entries for inline SVG volume covers (fixes EPUBCheck OPF-014)
        if opf_entry is not None:
            info, data = opf_entry
            if svg_hrefs:
                opf_txt = data.decode("utf-8")
                for rel_href in sorted(svg_hrefs):
                    def _add_svg_prop(match):
                        tag = match.group(0)
                        pm = re.search(r'properties="([^"]*)"', tag)
                        if pm:
                            props = pm.group(1).split()
                            if "svg" not in props:
                                props.append("svg")
                            return tag[:pm.start()] + f'properties="{" ".join(props)}"' + tag[pm.end():]
                        return re.sub(r"\s*/?>$", lambda end: f' properties="svg"{end.group(0)}', tag)
                    opf_txt = re.sub(
                        rf'<item\b[^>]*\bhref="{re.escape(rel_href)}"[^>]*/>',
                        _add_svg_prop,
                        opf_txt,
                    )
                data = opf_txt.encode("utf-8")
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.external_attr = info.external_attr
            zi.compress_type = info.compress_type
            zout.writestr(zi, data)

    os.replace(tmp_path, epub_path)


def run_pandoc_job(job):
    """Run one Pandoc conversion subprocess + XHTML post-process."""
    t0 = time.time()
    build_type, epub_version, img_folder, epub_path, cmd, old_name = job
    subprocess.run(cmd, check=True, capture_output=True)
    wrap_gallery_figures_and_volume_covers(epub_path, is_legacy=(build_type == "Legacy"))
    if old_name:
        shutil.copyfile(epub_path, os.path.join(os.path.dirname(epub_path), old_name))
    dt = time.time() - t0
    size_mb = os.path.getsize(epub_path) / (1024 * 1024)
    return (build_type, epub_version, img_folder, epub_path, size_mb, dt)


def move_leading_images_below_heading(content):
    """Put image lines that come before a chapter's first ## heading right after it."""
    lines = content.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("## "):
            break
    else:
        return content
    lead = [l for l in lines[:i] if l.strip()]
    if not lead or not all(l.lstrip().startswith("![") for l in lead):
        return content
    return "\n".join([lines[i], "", *[x for l in lead for x in (l, "")], *lines[i + 1:]]).strip()


def epub_basename(book_id, tl):
    """File name stem of a translation's EPUB: orv-fan.epub, orv-fan-legacy.epub."""
    return f"{book_id}-{tl}".lower()


def load_chapter(path_and_file):
    path, file = path_and_file
    post = frontmatter.load(path + file)
    return {**post.metadata, "content": post.content}


def main():
    wall_start = time.time()
    jobs = []

    for path in paths:
        print(f"{'='*80}\n---------- Preparing: {path} ----------")
        files = [f for f in os.listdir(path) if f.endswith(".md") and f != "0000.md"]
        chapters = defaultdict(list)

        with ThreadPoolExecutor(max_workers=min(16, (os.cpu_count() or 4) * 2)) as ex:
            for meta in ex.map(load_chapter, [(path, f) for f in files]):
                chapters[meta["section"]].append(meta)

        print(f"-----> Indexed {len(files)} files across {len(chapters)} sections.")
        masterMD = frontmatter.load(path + "0000.md")
        masterMD.content = masterMD.content.replace("{{DATE}}", today)

        bookTitle = masterMD["title"][0]["text"]
        bookID = masterMD["metaBook"]
        bookTL = masterMD["metaTl"]

        for section in chapters:
            chapters[section].sort(key=lambda x: int(x["index"]))
            content = ""
            for pos, chapter in enumerate(chapters[section]):
                chapter_content = chapter["content"].strip()
                if pos > 0:
                    # Only a part's first chapter keeps images above its heading: those land
                    # on the part's title page. Elsewhere they would end the previous chapter.
                    chapter_content = move_leading_images_below_heading(chapter_content)
                discussion_id = chapter["discussion"]
                # Compact gothic divider + inline footer instead of bulky 2-bullet list
                content += f"""{chapter_content}

```{{=html}}
<p class="epub-sep">&#10015;</p>
<p class="epub-footer"><a href="{REPO_URL}/discussions/{discussion_id}">Read Comments</a> &#183; <a href="{DISCORD_URL}">Discord</a></p>
```

"""
            masterMD.content = masterMD.content.replace(f"<!-- [{section}] -->", content)

        for build_type in ["Default", "Legacy"]:
            if build_type == "Default":
                img_folder = "./images_default"
                img_format = ".webp"
                epub_version = "epub3"
                css_file = "./scripts/assets/epub.css"
            else:
                img_folder = "./images_legacy"
                img_format = ".jpg"
                epub_version = "epub2"
                css_file = "./scripts/assets/epub_legacy.css"

            current_content = masterMD.content.replace("{{TYPE}}", build_type)
            current_content = normalize_and_annotate_images(
                current_content, "./images", img_folder, img_format
            )

            epub_filename = epub_basename(bookID, bookTL) + ("-legacy" if build_type == "Legacy" else "") + ".epub"
            md_filename = f"{bookID}_{bookTL}_{build_type}.md"
            epub_path = os.path.join("./epub", epub_filename)
            md_path = os.path.join("./epub", md_filename)

            # Strip EPUB3-only collection metadata when building EPUB2 Legacy so EPUBCheck passes
            temp_metadata = dict(masterMD.metadata)
            if build_type == "Legacy":
                for epub3_key in ("belongs-to-collection", "collection-type", "group-position"):
                    temp_metadata.pop(epub3_key, None)
            temp_post = frontmatter.Post(current_content, **temp_metadata)
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(frontmatter.dumps(temp_post))

            cmd = [
                "pandoc",
                md_path,
                f"--from={PANDOC_FROM}",
                f"--lua-filter={LUA_FILTER}",
                "-o",
                epub_path,
                f"--to={epub_version}",
                "--css",
                css_file,
                "--toc",
                "--toc-depth=2",
                "--split-level=2",
                f"--epub-cover-image={img_folder}/{bookID}/cover{img_format}",
                "--epub-title-page=false",
            ]
            old_name = OLD_RELEASE_NAMES.get((bookID, str(bookTL).lower())) if build_type == "Default" else None
            jobs.append((build_type, epub_version, img_folder, epub_path, cmd, old_name))

    prep_time = time.time() - wall_start
    # Cap at 2 workers so Pandoc's Haskell GC doesn't thrash CPU/memory (6 workers was slower!)
    workers = max(1, min(2, len(jobs), (os.cpu_count() or 2) // 2))
    print(f"\n{'='*80}\nPrepared {len(jobs)} EPUB jobs in {prep_time:.2f}s. Running {workers} parallel Pandoc builds...\n")

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(run_pandoc_job, job): job for job in jobs}
        for future in as_completed(futures):
            try:
                build_type, epub_version, _img_folder, epub_path, size_mb, dt = future.result()
                print(f"Done! {epub_path} ({epub_version}, {size_mb:.2f} MB in {dt:.1f}s)", flush=True)
            except subprocess.CalledProcessError as e:
                err = e.stderr.decode(errors="replace").strip() if e.stderr else str(e)
                print(f"ERROR building EPUB: {err}", flush=True)
                raise

    print(f"\nAll {len(jobs)} EPUBs built in {time.time() - wall_start:.1f}s total wall time.")


if __name__ == "__main__":
    main()
