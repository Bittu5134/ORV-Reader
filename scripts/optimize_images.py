import os
import subprocess
import re
from concurrent.futures import ProcessPoolExecutor, as_completed

# ============================================================
# CONFIGURATION
# ============================================================
SOURCE_DIR = "./images"
# Files whose image paths are rewritten when an image is renamed or converted
CHAPTERS_DIR = "./chapters"
IMAGE_CONTEXT_FILE = "./images/image_context.json"


def gh_log(msg, type="info"):
    """Format logs for GitHub Actions UI"""
    if type == "group":
        print(f"::group::{msg}", flush=True)
    elif type == "endgroup":
        print("::endgroup::", flush=True)
    elif type == "error":
        print(f"::error::{msg}", flush=True)
    else:
        print(msg, flush=True)


# ============================================================
# UTILS
# ============================================================
def get_clean_filename(filename, existing_names=None, max_len=64):
    """
    1. Strip extension.
    2. Remove non-alphanumeric chars (keep underscores).
    3. Truncate to max_len chars (leaving room for collision suffix if needed).
    4. Force .webp extension without silently overwriting existing files.
    """
    name_no_ext = os.path.splitext(filename)[0]
    clean_name = re.sub(r"[^a-zA-Z0-9_]", "", name_no_ext)[:max_len]
    if not clean_name:
        clean_name = "img"

    candidate = f"{clean_name}.webp"
    if not existing_names:
        return candidate

    n = 2
    while candidate.lower() in existing_names:
        suffix = f"_{n}"
        candidate = f"{clean_name[:max_len - len(suffix)]}{suffix}.webp"
        n += 1
    return candidate


# ============================================================
# IMAGE PROCESSOR
# ============================================================
def process_image(args):
    """
    In-place processing:
    - If WebP: Rename it (if name is dirty), never silently overwriting.
    - If Other: Convert to high-quality WebP (q92 m6, no resize) -> Delete Original.
    """
    file_path, new_filename = args
    directory = os.path.dirname(file_path)
    original_filename = os.path.basename(file_path)
    output_path = os.path.join(directory, new_filename)

    try:
        _, ext = os.path.splitext(original_filename)

        # CASE 1: Input is ALREADY WebP
        if ext.lower() == ".webp":
            if file_path == output_path:
                return f"✨ Skipped (Already clean): {original_filename}", None
            if os.path.exists(output_path):
                return f"❌ ERROR collision: {original_filename} -> {new_filename} already exists", None
            os.rename(file_path, output_path)
            return f"✏️ Renamed: {original_filename} -> {new_filename}", (file_path, output_path)

        # CASE 2: Input is NOT WebP (jpg, png, etc.)
        # Use q92 m6 (no resize) so images/ stays near-master quality for the website
        # and minimizes Stage 2 generation loss when building EPUBs.
        if os.path.exists(output_path):
            return f"❌ ERROR collision: {original_filename} -> {new_filename} already exists", None
        cmd = [
            "magick",
            file_path,
            "-quality",
            "92",
            "-define",
            "webp:method=6",
            "-strip",
            output_path,
        ]

        subprocess.run(cmd, check=True, capture_output=True)
        os.remove(file_path)

        return f"✅ Converted & Deleted Original: {original_filename} -> {new_filename}", (file_path, output_path)

    except subprocess.CalledProcessError as e:
        return f"❌ ERROR converting {original_filename}: {e.stderr.decode().strip()}", None
    except OSError as e:
        return f"❌ ERROR filesystem {original_filename}: {str(e)}", None
    except Exception as e:
        return f"❌ CRITICAL {original_filename}: {str(e)}", None


def rewrite_references(moves):
    """Point chapter Markdown and images/image_context.json at the new file names,
    so a converted or renamed image never breaks a chapter or loses its credits."""
    rel = lambda path: os.path.relpath(path, SOURCE_DIR).replace(os.sep, "/")
    mapping = {rel(old): rel(new) for old, new in moves}
    if not mapping:
        return
    rx = re.compile(r"(images/)(" + "|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)) + r")(?=[)\s\"'#?])")
    targets = [os.path.join(root, f) for root, _, files in os.walk(CHAPTERS_DIR) for f in files if f.endswith(".md")]
    if os.path.exists(IMAGE_CONTEXT_FILE):
        targets.append(IMAGE_CONTEXT_FILE)
    changed = 0
    for path in targets:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        new_text = rx.sub(lambda m: m.group(1) + mapping[m.group(2)], text)
        if new_text != text:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_text)
            changed += 1
    gh_log(f"Updated image links in {changed} files ({len(mapping)} images renamed).")


# ============================================================
# MAIN PIPELINE
# ============================================================
def run_pipeline():
    gh_log("📷 Starting In-Place Image Optimization", "group")

    valid_exts = (".jpg", ".jpeg", ".png", ".tiff", ".webp", ".avif")
    tasks = []

    if not os.path.exists(SOURCE_DIR):
        gh_log(f"Source directory {SOURCE_DIR} not found.", "error")
        return

    print(f"Scanning {SOURCE_DIR}...")
    # Two-pass collision-free naming per directory: reserve already-clean WebPs first
    for root, dirs, files in os.walk(SOURCE_DIR):
        # images/misc and images/art are web-only and keep their original filenames.
        if os.path.normpath(root) == os.path.normpath(SOURCE_DIR):
            dirs[:] = [d for d in dirs if d not in ("misc", "art")]
        candidates = sorted(f for f in files if f.lower().endswith(valid_exts))
        dir_reserved = set()
        # Pass 1: keep already-clean WebP names untouched (never break chapter links)
        assigned = {}
        for file in candidates:
            stem, ext = os.path.splitext(file)
            if ext.lower() == ".webp" and re.fullmatch(r"[a-zA-Z0-9_]+", stem):
                assigned[file] = file
                dir_reserved.add(file.lower())
        # Pass 2: assign clean unique names to dirty/non-WebP files
        for file in candidates:
            if file in assigned:
                continue
            new_name = get_clean_filename(file, dir_reserved)
            assigned[file] = new_name
            dir_reserved.add(new_name.lower())
        for file in candidates:
            tasks.append((os.path.join(root, file), assigned[file]))

    if not tasks:
        gh_log("No images found.", "info")
        gh_log("", "endgroup")
        return

    print(f"Found {len(tasks)} images. Processing with {os.cpu_count()} cores...")
    gh_log("", "endgroup")

    gh_log(f"Processing {len(tasks)} Images...", "group")

    moves = []
    with ProcessPoolExecutor() as executor:
        # Submit all tasks
        future_to_image = {executor.submit(process_image, task): task for task in tasks}

        for i, future in enumerate(as_completed(future_to_image)):
            result, move = future.result()
            if move:
                moves.append(move)

            # Show errors immediately, only show some success logs
            if "ERROR" in result or "CRITICAL" in result:
                gh_log(result, "error")
            # elif i % 10 == 0:
            else:
                print(f"[{i+1}/{len(tasks)}] {result}", flush=True)

    rewrite_references(moves)
    gh_log("All images processed successfully.", "endgroup")


if __name__ == "__main__":
    run_pipeline()
