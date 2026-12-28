// EPUB files attached to the latest GitHub release by .github/workflows/generate-epub.yml
// (names produced by scripts/build_epub.py: "{book}_{variant}.epub"; auto keeps the legacy names).
export const LEGACY = { orv: "orv_main.epub", cont: "orv_sequel.epub", side: "orv_side.epub" };
export default function () {
  return { base: "https://github.com/Bittu5134/ORV-Reader/releases/latest/download/", legacy: LEGACY };
}
