#!/usr/bin/env python3
"""Turn sequel chapters uploaded as .docx files into Markdown chapters.

New chapters of the sequel arrive as Word files. Drop them into
chapters/cont/mtl/ with the chapter number first in the name, for example
"1070 Episode 68. Super Giant Story (2).docx", and run:

    python scripts/import_cont.py

For each file this:
  1. reads the text with Pandoc (one paragraph per line);
  2. marks the special lines the way the old reader's import did:
       [ ... ]   system message, or constellation message (see 3)
       【 ... 】  outer god          「 ... 」  quote / quoted text
       (TL: ...) translator note    *          scene break
  3. tells system messages from constellation messages with
     scripts/assets/system_lines.csv. Lines the CSV does not know go to Gemini
     when GEMINI_KEY is set, and count as system messages otherwise. Either
     way they are added to the CSV so the next import knows them;
  4. creates the chapter's GitHub discussion (comments) when GITHUB_TOKEN is
     set, reusing one that already has the chapter's title;
  5. writes chapters/cont/mtl/NNNN.md and deletes the .docx.

The title is the file name without ".docx" (a leading "Chapter " is dropped).
.github/workflows/import-cont.yml runs this when .docx files are pushed.
"""

import csv
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import txt_to_md as t2m  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONT_DIR = ROOT / "chapters" / "cont" / "mtl"
SYSTEM_CSV = ROOT / "scripts" / "assets" / "system_lines.csv"
SITE = "https://orv.pages.dev"
REPO_OWNER, REPO_NAME, CATEGORY = "Bittu5134", "ORV-Reader", "General"
GEMINI_MODEL = "gemini-2.5-flash"


# --------------------------------------------------------------------------
# Text
# --------------------------------------------------------------------------


def docx_paragraphs(path: Path) -> list[str]:
    """The document's paragraphs, in order, as plain text."""
    out = subprocess.run(
        ["pandoc", str(path), "--from=docx", "--to=plain", "--wrap=none"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    paras = [" ".join(p.split("\n")).strip() for p in re.split(r"\n\s*\n", out)]
    return [p for p in paras if p]


def legacy_lines(paras: list[str]) -> list[str]:
    """The old .txt line format (see scripts/tools/txt_to_md.py), as processor.py made it."""
    lines = []
    for p in paras:
        if p.startswith("["):
            lines.append(f"<!>[{re.sub(r'[\[\]]', '', p)}]")
        elif p.startswith("【"):
            lines.append(f"<#>【{re.sub(r'[【】]', '', p)}】")
        elif p.startswith("「"):
            lines.append(f"<&>「{re.sub(r'[「」]', '', p)}」")
        elif p.startswith("(TL"):
            note = re.sub(r"[()]", "", p).replace("TL: ", "").replace("TL:", "").strip()
            lines.append(f"<?>{note}")
        elif p in {"*", "***", "* * *"}:
            lines.append("***")
        else:
            lines.append(p)
    return lines


def normalize(line: str) -> str:
    """The key system_lines.csv stores: lower case, numbers and quoted names blanked."""
    m = "".join(re.findall(r"[a-z0-9'<> ]?", line.lower()))
    m = re.sub(r"(\w)'(\w)", r"\1\2", m)
    m = re.sub(r"'.*?'", "BLANK", m)
    m = re.sub(r"[0-9]+", "0", m)
    m = re.sub(r"<.*?>", "NEBULA", m)
    return m.replace("'", "")


# --------------------------------------------------------------------------
# System or constellation
# --------------------------------------------------------------------------


def load_known() -> dict[str, bool]:
    with SYSTEM_CSV.open(encoding="utf-8") as f:
        return {row["line"]: row["type"] == "true" for row in csv.DictReader(f)}


def ask_gemini(lines: list[str], known: dict[str, bool]) -> list[bool] | None:
    """True for each line that is a system message. None if Gemini is unavailable."""
    key = os.environ.get("GEMINI_KEY")
    if not key or not lines:
        return None
    examples = [k for k, v in known.items() if v][:150] + [k for k, v in known.items() if not v][:150]
    prompt = (
        "Each input line is a bracketed message from the web novel Omniscient Reader's Viewpoint. "
        "Answer true if it is a system message (scenario, notification, status or skill text) and "
        "false if it is something a character or a constellation says. Reply with only a JSON array "
        "of booleans, one per input line, in order.\n\n"
        "Known examples (type,line):\n"
        + "\n".join(f"{str(known[e]).lower()},{e}" for e in examples)
        + "\n\nInput lines:\n"
        + "\n".join(lines)
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            text = json.load(r)["candidates"][0]["content"]["parts"][0]["text"]
        answer = json.loads(re.search(r"\[.*\]", text, re.S).group(0))
        if len(answer) != len(lines):
            raise ValueError(f"{len(answer)} answers for {len(lines)} lines")
        return [bool(a) for a in answer]
    except Exception as e:  # quota, network or a malformed reply: fall back
        print(f"  Gemini unavailable ({e}); unknown lines count as system messages")
        return None


def classify(chapters: list[list[str]]) -> None:
    """Turn <!> lines that are constellation messages into <@> lines, in place."""
    known = load_known()
    unknown = sorted({normalize(l[3:]) for ch in chapters for l in ch if l.startswith("<!>")} - known.keys())
    if unknown:
        answers = ask_gemini(unknown, known) or [True] * len(unknown)
        with SYSTEM_CSV.open("a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            for line, is_system in zip(unknown, answers):
                known[line] = is_system
                w.writerow(["true" if is_system else "false", line])
        print(f"  {len(unknown)} new bracketed lines added to {SYSTEM_CSV.relative_to(ROOT)}")
    for ch in chapters:
        for i, l in enumerate(ch):
            if l.startswith("<!>") and not known.get(normalize(l[3:]), True):
                ch[i] = "<@>" + l[3:]


# --------------------------------------------------------------------------
# Discussions
# --------------------------------------------------------------------------


def graphql(query: str, variables: dict) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    return payload["data"]


def discussion_for(title: str, slug: int, ids: dict) -> int | None:
    """The number of the chapter's discussion, created if there is none."""
    if not os.environ.get("GITHUB_TOKEN"):
        return None
    found = graphql(
        "query($q: String!) { search(query: $q, type: DISCUSSION, first: 10) { nodes { ... on Discussion { number title } } } }",
        {"q": f'repo:{REPO_OWNER}/{REPO_NAME} in:title "{title}"'},
    )
    for node in found["search"]["nodes"]:
        if node and node.get("title", "").strip() == title.strip():
            return int(node["number"])
    if not ids:
        repo = graphql(
            "query($o: String!, $n: String!) { repository(owner: $o, name: $n) { id discussionCategories(first: 25) { nodes { id name } } } }",
            {"o": REPO_OWNER, "n": REPO_NAME},
        )["repository"]
        ids["repo"] = repo["id"]
        ids["cat"] = next(c["id"] for c in repo["discussionCategories"]["nodes"] if c["name"] == CATEGORY)
    made = graphql(
        "mutation($r: ID!, $c: ID!, $t: String!, $b: String!) { createDiscussion(input: {repositoryId: $r, categoryId: $c, title: $t, body: $b}) { discussion { number } } }",
        {"r": ids["repo"], "c": ids["cat"], "t": title, "b": f"{SITE}/read/cont/mtl/{slug}/"},
    )
    return int(made["createDiscussion"]["discussion"]["number"])


# --------------------------------------------------------------------------


def main() -> None:
    files = sorted(
        (p for p in CONT_DIR.glob("*.docx") if re.match(r"\d+", p.name) and not p.name.startswith("~$")),
        key=lambda p: int(re.match(r"\d+", p.name).group(0)),
    )
    if not files:
        print("No .docx chapters to import.")
        return

    jobs = []
    for path in files:
        slug = int(re.match(r"\d+", path.name).group(0))
        raw_title = re.sub(r"\s+", " ", path.stem.replace("Chapter", "Ch")).strip()
        jobs.append((path, slug, raw_title, legacy_lines(docx_paragraphs(path))))
    classify([lines for *_, lines in jobs])

    ids: dict = {}
    for path, slug, raw_title, lines in jobs:
        info = t2m.parse_title("cont", raw_title)
        category, section = t2m.part_for("cont", slug, info)
        notes: list[str] = []
        plan = t2m.ImagePlan(Path("/nonexistent"))
        covers, blocks = t2m.convert_body(lines, "cont", plan, notes, first_in_part=False)
        dest = CONT_DIR / f"{slug:04d}.md"
        old = dest.read_text("utf-8") if dest.exists() else ""
        disc = re.search(r"^discussion:\s*(\d+)", old, re.M)
        meta = {
            "category": category,
            "discussion": int(disc.group(1)) if disc else discussion_for(raw_title, slug, ids),
            "episode": info["episode"],
            "index": slug,
            "section": section,
            "slug": slug,
            "title": info["title"],
        }
        dest.write_text(t2m.chapter_markdown(meta, covers, info["heading"], blocks), "utf-8")
        path.unlink()
        print(f"{path.name} -> {dest.relative_to(ROOT)} (discussion {meta['discussion'] or 'none'})")
        for n in notes:
            print(f"  note: {n}")


if __name__ == "__main__":
    main()
