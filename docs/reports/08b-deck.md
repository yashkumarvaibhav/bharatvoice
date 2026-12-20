# 08b · AU Voice Assist submission deck

Historical report. The linked presentation now contains 15 slides. See the [current results](../EVALUATION.md#submission-results).

## Progress

- FIX1 added the repository and on-request demo links, clarified the separate grading pass and enlarged the SIMULATED transfer and analytics crops. The list preserves all seven reason and language labels and omits the bars and counts. Re-rendered and reviewed all slides. Only slides 1, 8, 12 and 14 changed visually.

- Built the [14-slide PowerPoint](../../deck/AU-Voice-Assist.pptx) for D8 on the Phase 3 PptxGenJS foundation. The [builder](../../deck/build_deck.js) embeds the AU palette locally. Native notes separate spoken narration from sources.
- Used the README, D4, D5 and reports at `62cdd2b`. Slide 8 uses the populated D5 run table and note for `094243f` despite the stale pending line. The first pass, retry replacements, text-only timing and sample denominators stay visible. Published comparisons use D5's Kore.ai and Twilio references. Phase 3 commitments come from the original idea submission.
- Captured the [contact sheet](08b-sheet.jpg) with Playwright at 1600 × 900. The phone uses the fixed permanent block in fake speech mode. The separate console uses the offline queue fixture. Both use disposable SIMULATED banks. Slide 11 describes the earlier D6 typed replay. No paid API calls or cloud resources were needed for 08b.
- Reviewed all 14 LibreOffice PDF renders as PNGs. Checked the saved notes and source references. Raw screens and previews stay local. Portal submission and receipt remain with the owner.

## Rebuild

Use the README Linux quick-start dependencies with Node 24, Google Chrome, LibreOffice Impress, Calibri or Carlito, Poppler and free loopback ports 80, 443 and 8056. From the repository root run

```sh
uv sync --locked
npm ci --ignore-scripts --no-audit --no-fund
cd deck
npm ci --ignore-scripts --no-audit --no-fund
npm run capture
npm run diagrams
npm run build
npm run preview
```

Capture uses the disposable HTTPS rehearsal and a separate local PostgreSQL instance for the queue. Fresh captures can differ in timestamps. Mermaid CLI reads the two D4 blocks directly. Reuse existing local captures and diagrams for copy edits. The output is `deck/AU-Voice-Assist.pptx` and the review images are `deck/preview/slide-01.png` through `slide-14.png`.
