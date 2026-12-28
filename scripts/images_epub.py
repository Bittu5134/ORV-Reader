import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from PIL import Image

# ============================================================
# CONFIGURATION
# ============================================================
# Master website images (kept high-quality; never modified in-place)
SOURCE_DIR = "./images"
# Output for Default EPUB3 (color WebP)
WEBP_DIR = "./images_default"
# Output for Legacy EPUB2 (e-ink grayscale progressive JPEG)
JPEG_DIR = "./images_legacy"
# Stored inside images_default/ so it stays gitignored and rides with actions/cache
CACHE_MANIFEST_PATH = os.path.join(WEBP_DIR, ".cache_manifest.json")
# Optional per-image quality overrides from offline SSIMULACRA2 tuning
OVERRIDES_PATH = os.path.join(os.path.dirname(__file__), "assets", "epub_image_overrides.json")

# Priority 1: Always preserve the book covers
LOCKED = {
    "images/orv/cover.jpg",
    "images/cont/cover.jpg",
    "images/side/cover.jpg",
}

# Masters may be WebP (preferred, see scripts/optimize_images.py), JPEG or PNG
SOURCE_EXTS = (".webp", ".jpg", ".jpeg", ".png")

# 5-Rule parameters for Default EPUB3 WebP (always -define webp:method=6 -strip)
# Evaluated in strict priority order:
#   locked -> book_card -> portrait -> panorama -> engraving -> scene
DEFAULT_RULES = {
    "locked":    {"max_dim": 1600, "quality": 85, "sharp_yuv": False},
    # Part and episode covers (images/<book>/book/): shown full page
    "book_card": {"max_dim": 1600, "quality": 80, "sharp_yuv": False},
    "portrait":  {"max_dim": 1440, "quality": 75, "sharp_yuv": False},
    "panorama":  {"max_dim": 1600, "quality": 78, "sharp_yuv": False},
    "engraving": {"max_dim": 1280, "quality": 65, "sharp_yuv": False},
    "scene":     {"max_dim": 1440, "quality": 78, "sharp_yuv": False},
}

# Rule-aware parameters for Legacy EPUB2 grayscale progressive JPEG (lean 6" e-ink)
# Keeps gothic text cards, engravings, comics, and panoramas legible while minimizing size
LEGACY_RULES = {
    "locked":    {"max_dim": 960, "quality": 65, "gamma": "1.1"},
    "book_card": {"max_dim": 960, "quality": 60, "gamma": "1.1"},
    "engraving": {"max_dim": 800, "quality": 48, "gamma": None},   # Keep crisp ink contrast
    "panorama":  {"max_dim": 960, "quality": 55, "gamma": "1.1"},  # Prevent tiny squashed strips
    "portrait":  {"max_dim": 600, "quality": 55, "gamma": "1.1"},
    "scene":     {"max_dim": 600, "quality": 55, "gamma": "1.1"},
}


def detect_magick():
    """Supports ImageMagick 7 (`magick`) on Windows/Linux and IM6 (`convert`) on older Ubuntu."""
    exe = shutil.which("magick") or shutil.which("convert")
    if not exe:
        raise RuntimeError("Neither 'magick' nor 'convert' (ImageMagick) found on PATH.")
    return exe


def get_magick_version(magick_bin):
    try:
        out = subprocess.check_output([magick_bin, "-version"], text=True, stderr=subprocess.STDOUT)
        return out.splitlines()[0].strip() if out else "unknown"
    except Exception:
        return "unknown"


def load_overrides():
    if os.path.exists(OVERRIDES_PATH):
        with open(OVERRIDES_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return {k.replace("\\", "/"): int(v) for k, v in raw.items()}
    return {}


def load_cache():
    if os.path.exists(CACHE_MANIFEST_PATH):
        try:
            with open(CACHE_MANIFEST_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_cache(cache):
    os.makedirs(WEBP_DIR, exist_ok=True)
    tmp = CACHE_MANIFEST_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, sort_keys=True)
    os.replace(tmp, CACHE_MANIFEST_PATH)


def gh_log(msg, log_type="info"):
    """Format logs for GitHub Actions UI - safe for Windows UTF-8."""
    if log_type == "group":
        print(f"::group::{msg}", flush=True)
    elif log_type == "endgroup":
        print("::endgroup::", flush=True)
    elif log_type == "error":
        print(f"::error::{msg}", flush=True)
    else:
        print(msg, flush=True)


def classify_image(input_path, norm_key):
    """
    Classify an image using strict priority order:
      1. locked
      2. book_card  ("/book/" in path)
      3. portrait   ("/characters/" in path)
      4. panorama   (max(w/h, h/w) >= 1.85)
      5. engraving  (mean RGB spread < 6.0)
      6. scene      (fallback)
    Returns (rule, has_alpha, mean_sat, is_ink, width, height).
    `is_ink` is True only for monochrome high-frequency crosshatch/ink linework
    (99th-pct saturation <= 12 and mean edge gradient >= 25), keeping muted-color
    paintings and soft tonal illustrations out of posterization.
    """
    with Image.open(input_path) as im:
        w, h = im.size
        has_alpha = "A" in im.mode
        rgb = im.convert("RGB")
        rgb256 = rgb.copy()
        if max(w, h) > 256:
            rgb256.thumbnail((256, 256), Image.Resampling.BILINEAR)
        arr = np.asarray(rgb256, dtype=np.float32)
        sat = float((arr.max(axis=2) - arr.min(axis=2)).mean())

        is_ink = False
        if sat < 6.0:
            rgb512 = rgb
            if max(w, h) > 512:
                rgb512 = rgb.copy()
                rgb512.thumbnail((512, 512), Image.Resampling.BILINEAR)
            arr512 = np.asarray(rgb512, dtype=np.float32)
            sat_map = arr512.max(axis=2) - arr512.min(axis=2)
            sat_p99 = float(np.percentile(sat_map, 99))
            g = np.asarray(rgb512.convert("L"), dtype=np.float32)
            grad = float(np.abs(np.diff(g, axis=1)).mean() + np.abs(np.diff(g, axis=0)).mean())
            is_ink = (sat_p99 <= 12.0) and (grad >= 25.0)

    ar = max(w / max(h, 1), h / max(w, 1))
    if norm_key in LOCKED:
        rule = "locked"
    elif "/book/" in norm_key:
        rule = "book_card"
    elif "/characters/" in norm_key:
        rule = "portrait"
    elif ar >= 1.85:
        rule = "panorama"
    elif sat < 6.0:
        rule = "engraving"
    else:
        rule = "scene"

    return rule, has_alpha, sat, is_ink, w, h


def file_sha256_prefix(path, length=16):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:length]


# Hash of this script ensures ANY change to encoding flags/rules auto-busts every cache entry
SCRIPT_HASH = file_sha256_prefix(__file__, length=12)
OVERRIDES = load_overrides()


# ============================================================
# WORKER FUNCTION
# ============================================================
def process_image_suite(args):
    """
    Processes a master image (WebP, JPEG or PNG) into Default (5-rule WebP) and Legacy (e-ink JPEG).
    Skips re-encoding on cache hit; otherwise encodes both outputs in ONE magick call.
    """
    input_path, relative_path, magick_bin, magick_ver, cached_entry = args
    filename = os.path.basename(input_path)
    norm_rel = relative_path.replace("\\", "/")
    norm_key = f"images/{norm_rel}"

    webp_path = os.path.join(WEBP_DIR, os.path.splitext(relative_path)[0] + ".webp")
    jpeg_path = os.path.join(JPEG_DIR, os.path.splitext(relative_path)[0] + ".jpg")

    try:
        src_bytes = os.path.getsize(input_path)
        src_hash = file_sha256_prefix(input_path)
        fast_key = f"{SCRIPT_HASH}|{src_hash}|{OVERRIDES.get(norm_key, '')}|{magick_ver}"

        # Fast cache hit: avoid Pillow WebP decode/numpy saturation check entirely on warm cache
        if (
            cached_entry
            and cached_entry.get("fast_key") == fast_key
            and os.path.exists(webp_path)
            and os.path.exists(jpeg_path)
        ):
            return {
                "status": "success",
                "cached": True,
                "file": norm_key,
                "cache_entry": cached_entry,
                "rule": cached_entry["rule"],
                "src_bytes": src_bytes,
                "webp_bytes": os.path.getsize(webp_path),
                "jpeg_bytes": os.path.getsize(jpeg_path),
                "webp_q": cached_entry["webp_q"],
                "override": norm_key in OVERRIDES,
                "has_alpha": cached_entry["has_alpha"],
            }

        rule, has_alpha, _sat, is_ink, _w, _h = classify_image(input_path, norm_key)

        d_cfg = DEFAULT_RULES[rule]
        d_max = d_cfg["max_dim"]
        d_q = OVERRIDES.get(norm_key, d_cfg["quality"])
        if rule == "engraving":
            # Cap tonal/muted-color engraving overrides so they don't bloat EPUB size
            d_q = min(d_q, d_cfg["quality"])
        d_syuv = d_cfg["sharp_yuv"] or (rule == "locked" and "/book/" in norm_key)
        use_ink_p4 = (rule == "engraving") and is_ink

        l_cfg = LEGACY_RULES[rule]
        l_max = l_cfg["max_dim"]
        l_q = l_cfg["quality"]
        l_gamma = l_cfg["gamma"]

        cache_entry = {
            "fast_key": fast_key,
            "rule": rule,
            "webp_q": d_q,
            "has_alpha": has_alpha,
            "is_ink": is_ink,
        }

        os.makedirs(os.path.dirname(webp_path), exist_ok=True)
        os.makedirs(os.path.dirname(jpeg_path), exist_ok=True)

        # Single ImageMagick call: decode source once, write Default WebP from clone, then Legacy JPEG
        cmd = [
            magick_bin,
            "-respect-parentheses",
            input_path,
            "(",
            "+clone",
            "-resize", f"{d_max}x{d_max}>",
        ]
        if use_ink_p4:
            # 4-level lossless gray WebP keeps crosshatched ink razor-sharp at ~1/3 the size
            cmd += [
                "-colorspace", "gray",
                "-level", "5%,95%",
                "+dither",
                "-posterize", "4",
                "-define", "webp:lossless=true",
                "-define", "webp:method=6",
            ]
        else:
            cmd += [
                "-quality", str(d_q),
                "-define", "webp:method=6",
            ]
            if d_syuv:
                cmd += ["-define", "webp:use-sharp-yuv=true"]
        cmd += ["-strip", "-write", webp_path, "+delete", ")"]

        if has_alpha:
            # Flatten transparent cutouts onto white so JPEG never renders black backgrounds
            cmd += ["-background", "white", "-alpha", "remove", "-alpha", "off"]
        cmd += ["-resize", f"{l_max}x{l_max}>", "-colorspace", "gray"]
        if l_gamma:
            cmd += ["-gamma", l_gamma]
        cmd += [
            "-interlace", "plane",
            "-quality", str(l_q),
            "-strip",
            jpeg_path,
        ]

        subprocess.run(cmd, check=True, capture_output=True)

        return {
            "status": "success",
            "cached": False,
            "file": norm_key,
            "cache_entry": cache_entry,
            "rule": rule,
            "src_bytes": src_bytes,
            "webp_bytes": os.path.getsize(webp_path),
            "jpeg_bytes": os.path.getsize(jpeg_path),
            "webp_q": d_q,
            "override": norm_key in OVERRIDES,
            "has_alpha": has_alpha,
        }

    except subprocess.CalledProcessError as e:
        err_msg = e.stderr.decode(errors="replace").strip() if e.stderr else str(e)
        return {"status": "error", "file": filename, "msg": err_msg}
    except Exception as e:
        return {"status": "critical", "file": filename, "msg": str(e)}


# ============================================================
# MAIN PIPELINE
# ============================================================
def run_pipeline():
    start_time = time.time()
    gh_log("🚀 Starting EPUB Image Suite Generation (Cached Single-Call)", "group")

    if not os.path.exists(SOURCE_DIR):
        gh_log(f"Source directory {SOURCE_DIR} not found.", "error")
        return

    magick_bin = detect_magick()
    magick_ver = get_magick_version(magick_bin)
    no_cache = "--no-cache" in sys.argv
    old_cache = {} if no_cache else load_cache()
    tasks = []

    for root, dirs, files in os.walk(SOURCE_DIR):
        # Misc and art (web-only) are never encoded for the EPUB.
        if os.path.normpath(root) == os.path.normpath(SOURCE_DIR):
            dirs[:] = [d for d in dirs if d not in ("misc", "art")]
        for file in sorted(files):
            if file.lower().endswith(SOURCE_EXTS):
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, SOURCE_DIR)
                norm_key = f"images/{rel_path.replace(os.sep, '/')}"
                tasks.append((full_path, rel_path, magick_bin, magick_ver, old_cache.get(norm_key)))

    if not tasks:
        gh_log("No WebP images found in source.", "info")
        gh_log("", "endgroup")
        return

    print(
        f"Found {len(tasks)} master images | {len(OVERRIDES)} SS2 overrides | "
        f"{len(old_cache)} cached entries | {os.cpu_count()} cores | {magick_ver}"
    )
    gh_log("", "endgroup")

    gh_log(f"Generating Suite for {len(tasks)} Images...", "group")
    success_count = 0
    cached_count = 0
    error_count = 0
    new_cache = {}
    stats = defaultdict(lambda: {"n": 0, "src": 0, "webp": 0, "jpeg": 0, "ovr": 0, "alpha": 0})
    totals = {"src": 0, "webp": 0, "jpeg": 0}

    with ProcessPoolExecutor() as executor:
        future_to_image = {executor.submit(process_image_suite, t): t for t in tasks}

        for i, future in enumerate(as_completed(future_to_image)):
            result = future.result()
            if result["status"] == "success":
                success_count += 1
                cached_count += int(result["cached"])
                new_cache[result["file"]] = result["cache_entry"]
                s = stats[result["rule"]]
                s["n"] += 1
                s["src"] += result["src_bytes"]
                s["webp"] += result["webp_bytes"]
                s["jpeg"] += result["jpeg_bytes"]
                s["ovr"] += int(result["override"])
                s["alpha"] += int(result["has_alpha"])
                totals["src"] += result["src_bytes"]
                totals["webp"] += result["webp_bytes"]
                totals["jpeg"] += result["jpeg_bytes"]
                if (i + 1) % 100 == 0 or (i + 1) == len(tasks):
                    print(
                        f"[{i+1}/{len(tasks)}] ✅ Done ({cached_count} cached, "
                        f"{success_count - cached_count} encoded)",
                        flush=True,
                    )
            else:
                error_count += 1
                gh_log(f"❌ Failed: {result['file']} -> {result['msg']}", "error")

    save_cache(new_cache)
    gh_log("", "endgroup")

    duration = time.time() - start_time
    gh_log("📊 Suite Generation Summary", "group")
    mb = 1024 * 1024
    print(
        f"Total Time: {duration:.2f}s | Success: {success_count} "
        f"(Encoded: {success_count - cached_count}, Cached: {cached_count}) | Failed: {error_count}"
    )
    if totals["src"] > 0:
        dw = (totals["webp"] / totals["src"] - 1) * 100
        dl = (totals["jpeg"] / totals["src"] - 1) * 100
        print(
            f"Master:  {totals['src']/mb:6.2f} MB | "
            f"Default WebP: {totals['webp']/mb:6.2f} MB ({dw:+.1f}%) | "
            f"Legacy JPEG: {totals['jpeg']/mb:6.2f} MB ({dl:+.1f}%)"
        )
        print(f"\n{'Rule':10s} {'Cnt':>4s} {'Ovr':>4s} {'RGBA':>4s} {'Master MB':>10s} {'Default MB':>11s} {'Legacy MB':>10s}")
        for rule in ("locked", "book_card", "portrait", "panorama", "engraving", "scene"):
            s = stats[rule]
            if not s["n"]:
                continue
            print(
                f"{rule:10s} {s['n']:4d} {s['ovr']:4d} {s['alpha']:4d} "
                f"{s['src']/mb:10.2f} {s['webp']/mb:11.2f} {s['jpeg']/mb:10.2f}"
            )
    gh_log("", "endgroup")

    if error_count:
        raise SystemExit(1)


if __name__ == "__main__":
    run_pipeline()
