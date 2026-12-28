# Product
<!-- impeccable:product-schema 1 -->

> Written from the maintainer's brief in the v3 rewrite conversation (2026-12-28). Items marked *(inferred)* were not confirmed directly.

## Platform
web

## Users
Fans of *Omniscient Reader's Viewpoint* reading the main story (551 chapters), the ongoing sequel and the one-shot side stories, mostly on phones, often in long sessions at night. Returning readers jump straight back to the chapter they left. *(inferred: reading in the dark is the main use scene, so the reader defaults to a dark theme.)*

## Product Purpose
A free, ad-free online reader and EPUB source for ORV fan translations. Success: a reader opens a chapter fast on a slow phone, reads without distraction, tunes the page to their taste, and comes back to the exact spot.

## Positioning
Community-maintained: every chapter is a Markdown file anyone can correct on GitHub, several translations can live side by side with an automatic "best available" pick per chapter, and in-novel system messages, constellation voices and system windows are rendered the way the novel presents them.

## Operating Context
Static site on Cloudflare Pages built with Eleventy. Chapters in `chapters/{book}/{tl}/`. Comments via Giscus (GitHub Discussions). EPUBs from GitHub Releases. A sister site exists for Lord of the Mysteries (Lotm-Reader), which shares the pipeline but not the look.

## Capabilities and Constraints
- Existing chapter URLs (`/stories/{book}/read/ch_{n}`) must keep working.
- Very small bundles; site pages work without JavaScript.
- Many reader settings, as in the original reader: themes, fonts, sizes, spacing, and a style choice per in-novel block type (system message, system window, constellation, outer god, quote, note).
- Translations are placeholders (`tl-a`, `tl-b`) until the re-translation lands.

## Brand Commitments
- Binding visual references: the original ORV-Reader site (`website_legacy/`) for the reader page, and the `v2-rewrite` branch for the home, story and book pages (star background, thin white frame with crossing corners, the ORV emblem banner, glass-break corners, 2px white borders, monospace uppercase labels, starstream blue `#5da9ff`).
- Solid colours and solid backgrounds. No translucency, blur, glows or gradients. No background animation.
- The reader page is distraction-free, like the original reader.
- Layout and sizing may follow Lotm-Reader; its styling may not.

## Evidence on Hand
- Art: `website/src/assets/img/` (banner, background, glass-break effect), covers in `images/covers/`, 204 illustrations in `images/`.
- Copy: the home-page quote, donate page text and links from the original site.

## Product Principles
1. Reading comes first; everything else stays out of the way until asked for.
2. Readers keep control: every visual choice in the reader can be changed and is remembered.
3. Old links, old settings and old comment threads keep working.
4. Light enough for a cheap phone on mobile data.
