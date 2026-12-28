# How to Contribute

Welcome to the **ORV-Reader** project! 🧐

First off, **thank you** for considering contributing. This project relies on fans like you to fix typos, improve formatting, and keep the reading experience good for everyone.

**Don't worry if you are not a programmer or have never used GitHub before.** This guide is written specifically for you! You cannot "break" the website, so feel free to jump in.

---

## 📚 Table of Contents

1.  [The Easy Guide: How to Edit](#-the-easy-guide-how-to-edit)
2.  [Where the Chapters Live](#-where-the-chapters-live)
3.  [Chapter File Format](#-chapter-file-format)
4.  [Old Tag to New Syntax](#-old-tag-to-new-syntax)
5.  [Translation and Editorial Rules](#-translation-and-editorial-rules)
6.  [Footnotes](#-footnotes)
7.  [Adding Images](#-adding-images)
8.  [Adding a Translation](#-adding-a-translation)
9.  [Building Locally](#-building-locally)
10. [What Should I Fix?](#-what-should-i-fix)

---

## 🚀 The Easy Guide: How to Edit

You can edit chapters directly in your web browser. You don't need to download anything! You can follow these steps, or report any issues in our community [**Discord server**](https://discord.gg/CZdNvKaNNr).

### Step 1: Find the Chapter
1.  Navigate to the `chapters` folder in this repository.
2.  Click on the folder for the book (for example `orv` or `cont`).
3.  Click on the translation (for example `fan`).
4.  Open the `NNNN.md` file for the chapter you want to fix (for example `0001.md` for Chapter 1).

### Step 2: Click the Pencil
1.  Look at the top-right corner of the file viewer.
2.  Click the **Pencil Icon** (✏️) that says "Edit this file".
    * *Note: If you don't have a GitHub account, it will ask you to sign up. It's free and takes 1 minute!*
3.  GitHub will create a "Fork" (your own personal copy) of the file. This is normal!

### Step 3: Make Your Changes
1.  You are now in the **Web Editor**. It looks like a normal text box.
2.  Fix the typos, add emphasis, or correct the formatting.
3.  **Preview:** Click the "Preview" tab at the top of the editor to see how your changes look before saving.

### Step 4: Save (Commit) & Submit
1.  Scroll to the bottom of the page to the **"Commit changes"** box.
2.  **Commit message:** Write a short sentence about what you did.
    * *Example:* "Fixed typo in paragraph 3" or "Added missing scene break".
3.  Click the green **"Propose changes"** button.
4.  On the next page, click the green **"Create pull request"** button.
5.  Click **"Create pull request"** one more time to confirm.

🎉 **Done!** You have submitted your changes. A maintainer will review them and merge them into the site.

---

## 📁 Where the Chapters Live

Chapters are stored as Markdown files in `chapters/<book>/<translation>/NNNN.md`. `NNNN` is the chapter number, always four digits and zero padded (`0001.md`, `0553.md`).

| Book | Folder | Translations |
| --- | --- | --- |
| Omniscient Reader's Viewpoint (main story) | `chapters/orv/` | `fan` (Fan Translation), `sample` (placeholder for testing) |
| The Sequel | `chapters/cont/` | `mtl` (Edited MTL), `sample` (placeholder for testing) |
| One Shot Stories | `chapters/side/` | `fan` (Fan Translation) |

Every translation folder also has a `0000.md` file. That is the **master file**: it holds the EPUB metadata and the Foreword and Afterword. Edit it only when you need to change the book's details, the translator credits, or the front matter of the EPUB. See [Adding a Translation](#-adding-a-translation).

Translation folders named `sample` are placeholders used for testing. Do not edit them for real corrections.

**New sequel chapters** can still be uploaded as Word files. Put the `.docx` in `chapters/cont/mtl/`, named with the chapter number first (`1070 Episode 68. Super Giant Story (2).docx`), and push it to `main`. The **Import Sequel Chapters** workflow turns it into `1070.md` (lines starting with `[`, `【`, `「` and `(TL` become the matching markers), creates the chapter's comment discussion and removes the `.docx`. To do the same locally, run `python scripts/import_cont.py` (needs Pandoc).

---

## 🧾 Chapter File Format

Every chapter file has three parts: a **front matter** block, a **chapter heading**, and the **body**.

### 1. Front Matter

The front matter sits between two `---` lines at the very top of the file. A complete example:

```markdown
---
category: "Part 1"
discussion: 8
episode: "Prologue"
index: 1
section: "part1"
slug: 1
title: "Prologue - Three Ways to Survive in a Ruined World."
---
```

| Field | What it is |
| --- | --- |
| `category` | The part or arc shown in the chapter list, for example `"Part 1"`. |
| `discussion` | The GitHub Discussion number used for the comments under the chapter. |
| `episode` | The episode label shown in the chapter list. |
| `index` | The chapter's position in the book's order. |
| `section` | The section key used to group chapters, for example `"part1"`. |
| `slug` | The chapter number. It is the last part of the reader URL. |
| `title` | The chapter title. Keep it in sync with the `##` heading. |

The reader URL for a chapter is `/read/<book>/<translation>/<slug>/`, for example `https://orv.pages.dev/read/orv/fan/1/`.

### 2. Chapter Heading

The first line after the front matter is the chapter heading. Use a single `##` for the chapter:

```markdown
## Ch 1: Prologue - Three Ways to Survive in a Ruined World.
```

Use `###` for headings inside a chapter. Don't use `#` in a chapter file; that level is for the Foreword, Afterword, and Part titles in the `0000.md` master file.

### 3. Body

Write the story below the heading. The rules below cover everything you will need.

#### Paragraphs
**Every line is its own paragraph.** A single line break starts a new paragraph, just like the old `.txt` files. You do not need blank lines between paragraphs. Keep one paragraph per line.

#### Emphasis
* Italics: `*italic*` (for internal thoughts, sound effects, emphasis)
* Bold: `**bold**` (for shouting, strong emphasis)

#### Scene Breaks
Write `***` on its own line where the scene changes or time passes. It shows as a horizontal line on the site and in the EPUB.

#### Markers
Put a marker at the **start of a line** to format the whole line:

| Marker | Use it for | Example |
| --- | --- | --- |
| `!> ` | System messages (skill activations, status updates) | `!> [Exclusive skill 'Way of the Wind Lv. 10' is activated to the limit!]` |
| `@> ` | Constellation speech (a constellation or transcendent speaking in their true voice) | `@> [These incarnations have gotten really lazy]` |
| `#> ` | Outer God speech (Devourer of Dreams, Secretive Plotter, etc.) | `#> 【The void whispers in your mind.】` |
| `&> ` | Quotes, book passages, special narration | `&> 「To the Breaking the Sky Sword Namgung Minyoung, the First Murim was home.」` |
| `?> ` | Translator or editor notes | `?> Dokja can mean 'only child', 'reader', or 'individualist' in Korean.` |

Use the bracket type shown: square `[ ]` for system and constellation messages, corner `【 】` for Outer God speech, and corner `「 」` for quotes.

#### Multi-line Blocks (Fenced Divs)
When several lines belong together, wrap them in a fenced div. The opening line says what kind of block it is, and the block ends with `:::` on its own line.

| Block | Opening line | Use it for |
| --- | --- | --- |
| Window | `::: window` | System windows, scenario windows, info boxes. A first line in `[brackets]` becomes the window title. |
| Box | `::: box` | A plain box for notes or text that should stand apart from the story. |
| System | `::: system` | Several lines of system messages in a row. |
| Constellation | `::: constellation` | Several lines of constellation speech in a row. |
| Outer God | `::: outergod` | Several lines of Outer God speech in a row. |
| Quote | `::: quote` | Several lines of quoted text in a row. |
| Notice | `::: notice` | Several lines of translator notes in a row. |

Markers can be used inside a window. Example:

```markdown
::: window
[People Listed in the Bookmark Slots]
1\. The Delusion Demon Kim Namwoon (Understanding 25).
2\. Steel Sword Lee Hyunsung (Understanding 35).
3\. Empty slot.
:::
```

#### Images
Images use standard Markdown with the `hidden-caption` class, which hides the caption under the picture on the site:

```markdown
![Alt text](../../../images/orv/0002_yoo_sangah_smiled_brightly.jpg){.hidden-caption}
```

The path is relative to the chapter file. From `chapters/orv/fan/`, `../../../` goes back to the repository root. See [Adding Images](#-adding-images) for where image files go.

#### Part Covers
The **first chapter of each part** starts with the part cover, placed **above** the `##` heading and marked with `fetchpriority="high"`. The cover is used as the EPUB's part title page and as the gallery's part cover:

```markdown
![Part 1, Volume 1 (Episodes 01-06)](../../../images/orv/book/cover_part_1_002_vol_1_episodes_01_06.jpg){.hidden-caption fetchpriority="high"}

## Ch 1: Prologue - Three Ways to Survive in a Ruined World.
```

#### Escaping
Markdown treats some characters as syntax. When one of these appears at the start of a line or in the middle of a name, escape it with a backslash `\`:

| Problem | Escape | Example |
| --- | --- | --- |
| A bare `<` starts HTML | `\<` | `\<Kim Dokja Company>` |
| A line starting with `*` (would become a list) | `\*` | `\*sigh*` |
| A line starting with a number and a period | `1\.` | `1\. The Delusion Demon...` |
| A line starting with `#` | `\#` | `\# Not a heading` |
| `~`, `^`, `$` | `\~` `\^` `\$` | `\$100` |

#### Allowed Inline HTML
Only these HTML tags are allowed inside a chapter: `<br>`, `<i>`, `<b>`, `<u>`, `<s>`, `<sup>`, `<sub>`, `<span>`, and `<ruby>`. Use `<br>` for a line break inside a single paragraph, such as an author name on a new line of a quote:

```markdown
&> 「This is the power of Transcendence <br>- Yoo Jonghyuk」
```

Other HTML tags are not supported, so do not use them.

### Complete Example

```markdown
---
category: "Part 1"
discussion: 8
episode: "Prologue"
index: 1
section: "part1"
slug: 1
title: "Prologue - Three Ways to Survive in a Ruined World."
---

![Part 1, Volume 1 (Episodes 01-06)](../../../images/orv/book/cover_part_1_002_vol_1_episodes_01_06.jpg){.hidden-caption fetchpriority="high"}

## Ch 1: Prologue - Three Ways to Survive in a Ruined World.

&> 「There are three ways to survive in a ruined world.」

A web novel platform filled the screen of my old smartphone.
*Really? This is the end?*
!> [The main scenario has started.]
@> [These incarnations have gotten really lazy]
#> 【The void whispers in your mind.】
?> 'Dokja' can mean 'only child', 'reader', or 'individualist' in Korean.[^1]

::: window
[People Listed in the Bookmark Slots]
1\. The Delusion Demon Kim Namwoon (Understanding 25).
2\. Steel Sword Lee Hyunsung (Understanding 35).
3\. Empty slot.
:::

***

[^1]: Footnote text, shown as a popup on the site.
```

---

## 🔁 Old Tag to New Syntax

If you are updating an old chapter, or you remember the old tags, use this table to convert them. The old `.txt` files are gone; every chapter is now a `.md` file.

| Old tag (`.txt`) | New syntax (`.md`) | Notes |
| --- | --- | --- |
| `<title>Chapter 1: ...` | Front matter `title:` field plus a `## Chapter 1: ...` heading | The title goes in the front matter and the heading. |
| `<cover>[file][alt]` | `![alt](path){.hidden-caption fetchpriority="high"}` above the `##` heading | Only for the first chapter of a part. |
| `<!>[text]` | `!> [text]` | System messages. |
| `<@>[text]` | `@> [text]` | Constellation speech. |
| `<#>【text】` | `#> 【text】` | Outer God speech. |
| `<&>「text」` | `&> 「text」` | Quotes. |
| `<?>text` | `?> text` | Translator notes. |
| `<img>[file][alt]` | `![alt](path){.hidden-caption}` | Mid-chapter images. |
| `+` ... `+` (window) | `::: window` ... `:::` | A first line in `[brackets]` is still the window title. |
| `++` ... `++` (box) | `::: box` ... `:::` | Plain box. |
| `<br>` inside a quote | `<br>` | Still allowed. |
| `***` with blank lines around it | `***` | Blank lines are no longer needed. |
| Blank line between paragraphs | Nothing. Each line is its own paragraph. | Do not add blank lines between paragraphs. |
| `*italic*`, `**bold**` | `*italic*`, `**bold**` | Unchanged. |
| (none) | `[^1]` and `[^1]: note` | New footnote syntax. |

---

## ⚖️ Translation and Editorial Rules

We are a community translation, so consistency matters more than personal style. Please follow these rules.

### Story and Translation Choices
* **Don't change the story.** Do not alter the plot, dialogue, or scenes unless you are fixing an obvious typo or a clear error.
* **Don't rewrite translation choices** that are working. Only change a translation when there is a clear error or it is confusing.
* **Stay in the existing translation.** Do not touch unrelated chapters when you are fixing one chapter.

### Glossary and Term Consistency
* **Check before you change a name.** Look at how the same name, skill, or scenario title is spelled in other chapters, and match it.
* **Romanize Korean names consistently.** Use the same romanization for the same person across the whole book.
* **Keep skill names and scenario titles as they appear in the canon.** Use the spelling already used in the chapters.
* **Keep the same term for the same thing** across chapters (for example, the same name for a constellation or a skill).

### Using the Right Marker
* **System messages (`!>`)** are for actual game system text: skill activations, status updates, and scenario announcements. Do not use them for regular speech or narration.
* **Constellation speech (`@>`)** is for a constellation, dokkaebi, or transcendent speaking directly. Do not use it for an ordinary character.
* **Outer God speech (`#>`)** is for Outer Gods such as the Devourer of Dreams or the Secretive Plotter. Use 【】 brackets.
* **Quotes (`&>`)** are for book passages, epigraphs, and special narration or emphasis. Do not use them for regular dialogue.
* **Translator notes (`?>`)** explain Korean words, cultural references, or anything that may confuse readers. Keep them short and useful.

### Writing and Reading
* **Typos and grammar:** Fix typos, misspellings, and grammar. Watch for "its/it's", "your/you're", and "there/their/they're".
* **Narrative flow:** Make sure dialogue is clearly attributed, scene changes are clear, and the text reads naturally.
* **Clarity:** System messages, dialogue, and narration should be easy to tell apart.
* **Be consistent:** If you are not sure, look at how other chapters handle the same situation.

### Things to Avoid
* Do not add raw HTML. Use the syntax in this guide.
* Do not change the front matter of a chapter (except `title` when fixing a typo) unless you know what each field does.
* Do not change `slug`, `index`, or `discussion` numbers. They are used to link chapters, comments, and the site together.

---

## 🦶 Footnotes

Translator notes can also be footnotes. A footnote shows as a popup on the site and as a note in the EPUB.

1. Put a marker `[^1]` where the note goes, right after the word or sentence it explains.
2. Write the note anywhere in the chapter as `[^1]: note text`. Give each note a different number.

```markdown
?> Dokja can mean 'only child', 'reader', or 'individualist' in Korean.

The bookshelf held a hundred novels.[^1]

[^1]: Every novel on the shelf was read by Kim Dokja, the sole reader of the story.
```

Use footnotes for longer notes. Use the `?>` marker for short notes that belong in the text.

---

## 🖼️ Adding Images

Want to add artwork or an illustration to a chapter? That's awesome! Here's how:

1.  **Check for duplicates and spoilers first.** Make sure the image isn't already in `images/` and doesn't spoil future chapters.
2.  **Avoid watermarked or "DO NOT USE" images.** Skip commissions marked `SAMPLE`, `FOR DISPLAY ONLY`, or `DO NOT REPOST`.
3.  **Place the file in the right folder:**
    * Chapter illustrations: `images/<book>/NNNN_<name>.<ext>`, for example `images/orv/0002_yoo_sangah_smiled_brightly.jpg`.
    * Cover images: `images/<book>/book/`.
    * Web-only art (galleries, fan art that should not be in the EPUB): `images/misc/`. Files here are never added to the EPUB.
4.  **Reference it in the chapter file** with the `{.hidden-caption}` syntax shown in [Chapter File Format](#images). Put the image right after the paragraph it belongs to.
5.  **Give a short, spoiler-free alt text.** It is used for accessibility and shown to readers who cannot see the picture.
6.  **Add the artist credit.** Credit the artist in [license.md](./license.md) under "Artwork credits" and, for web-only art, in the gallery data described below.

### Artwork Credits for the Gallery

The `/gallery/` page reads artist and source data from the `"art"` block of each image's record in `images/image_context.json`. Edit only the `"art"` block:

```json
{
  "path": "images/misc/han_sooyoung_fanart_1.jpg",
  "...": "other fields are generated",
  "art": { "kind": "fan", "artist": "", "credit_basis": "", "tags": [] }
}
```

* `kind`: `official` (publisher or author art), `fan` (community art), or `unsorted` (not checked yet).
* `artist`: leave it empty if you do not know. **Never guess a credit.**
* `credit_basis` and `source`: optional notes showing where the credit came from, such as a watermark or the artist's post.

After you add, move, or rename images, run `python3 scripts/tools/build_image_context.py --sync` so new files get a record. The script keeps every `"art"` block it finds.

---

## 🌐 Adding a Translation

A book can have more than one translation, and each one appears in the translation picker. To add one:

1.  Create the folder `chapters/<book>/<newtl>/`, for example `chapters/orv/myfan/`.
2.  Copy the `0000.md` from another translation of the same book into the new folder, then change:
    * `metaTl`: the folder name, for example `myfan`.
    * `metaTlLabel`: the name shown in the translation picker, for example `"My Translation"`.
    * `metaTlDescription` (optional): a short description shown with the label.
    * `metaDefault: true` (optional): only on the translation that should open by default.
    * The `translator` credit in the `contributor` list.
3.  Create chapter files with the **same slugs** (the same `NNNN.md` names) as the other translations. You can copy them and replace the text.
4.  Once the files exist, the site and the EPUB builder pick the translation up automatically.

---

## 🛠️ Building Locally

You only need this if you want to preview your changes on your own computer before they go live.

Website:

```bash
python scripts/build_web.py
cd website
npm install
npm run dev
```

EPUBs (requires `pandoc` and ImageMagick):

```bash
python scripts/images_epub.py
python scripts/build_epub.py
```

Python dependencies: `python-frontmatter`, `imagesize`, `pillow`, `numpy`, and `pyyaml`.

---

## ✅ What Should I Fix?

Great first contributions include:

*   **Typos, punctuation, and missing emphasis** (especially internal thoughts using `*...*`).
*   **Wrong markers.** A system message written as plain text, or constellation speech using the system marker.
*   **Scene break consistency** (`***`) and stray lines that should be joined into one paragraph.
*   **Misplaced images or generic captions.** Make sure the art sits right after the matching paragraph.
*   **Missing or incorrect footnotes** (`[^1]`).
*   **Broken formatting** on the website or in downloaded EPUBs.

### Quick Review Checklist

Before you submit, check that:

- [ ] The front matter is intact and between two `---` lines.
- [ ] There is one `##` heading after the front matter.
- [ ] Markers (`!>`, `@>`, `#>`, `&>`, `?>`) are at the start of a line and use the right brackets.
- [ ] Fenced divs open and close (`::: window` and `:::`).
- [ ] Every image path exists and the image has `{.hidden-caption}`.
- [ ] Lines that begin with a number and a period, or with `#` or `*`, are escaped.
- [ ] Names and terms match the other chapters.

If you're unsure about a fix, open an issue with the chapter number and a short snippet, or ask on [Discord](https://discord.gg/CZdNvKaNNr), and we'll review it!

---

Thank you for helping make ORV-Reader better for everyone! Every contribution, no matter how small, makes a difference. 💜
