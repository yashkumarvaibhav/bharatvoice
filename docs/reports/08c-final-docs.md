# 08c · Final documentation and presentation

Historical report. The linked presentation now contains 15 slides. See the [current results](../EVALUATION.md#submission-results).

## Progress

- Updated the [overview and disclosures](../../README.md), [architecture](../ARCHITECTURE.md) and [evaluation](../EVALUATION.md) for build `1eb8f66`. The orchestrator supplied the 19 December 2026 aggregates. The organiser replay reached 170/184 and the private set reached 139/160 after one rerun of 11 timed-out calls. Both measured typed input with SIMULATED banking. No private questions or individual replies are included.
- Separated earlier regional and accessibility checks from final results. Synthetic speech, unreviewed wording and the Hinglish slowdown limitation remain explicit. The connected-minute cost is a projection.
- Rebuilt the [14-slide PowerPoint](../../deck/AU-Voice-Assist.pptx) with [the builder](../../deck/build_deck.js) and the existing 08b SIMULATED captures. Slides 7–10 cover language support, organiser cases, private grading and cost. [Contact sheet](08c-deck-sheet.jpg).

## Reproduction

Follow the [08b setup](08b-deck.md#rebuild). With the 08b captures already present, run the following from the repository root. The diagram step renders both Mermaid blocks from the architecture document. LibreOffice and Poppler produce the local PNGs in `deck/preview/`. Only the contact sheet goes into Git alongside the deck and source.

```sh
cd deck
npm run diagrams
npm run build
npm run preview
montage preview/slide-*.png -tile 3x5 -geometry '520x293+6+6' -background '#dfd9e6' -quality 90 ../docs/reports/08c-deck-sheet.jpg
```

No paid evaluations, speech calls or AWS operations were needed.
