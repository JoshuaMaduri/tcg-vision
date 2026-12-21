# Card detection dataset

Draft protocol for the Phase 1 detection dataset. Items marked **(decide)** need a choice before
capture starts.

## Source and licensing
- Self-captured photos of physical cards **you own**. No scraped or downloaded imagery.
- Images are stored outside git, in `~/Documents/tcg-vision-data` by default
  (`TCG_VISION_DATASET_DIR` changes it).
- People or hands may appear in frames; keep personal items out of shot. Do not use anyone else's
  images without their consent.

## Class definitions
| Class | Definition |
| --- | --- |
| `trading_card` | One physical card, any face, sleeved or not, at least ~30% visible. Annotate all four corners (polygon), including estimated corners hidden by occlusion, and tag the image as occluded. |

Later classes (`deck`, `card_stack`, `player_hand`, `non_card_object`) are not annotated yet.

## Capture plan (20–50 distinct cards)
Each capture **session** fixes one camera position and one lighting setup. Within a session, vary:

| Factor | Values |
| --- | --- |
| Rotation | 0, 90, 180, 270 and arbitrary angles |
| Position | every playmat region, including edges |
| Cards per frame | 1, 2–5, 6–10, 10+ |
| Face | face-up, face-down |
| Occlusion | none, hand over card, card over card |
| Sleeves | none, clear, coloured, matte |

Across sessions, vary lighting (daylight, warm indoor, cool indoor, dim) and background
(playmat, bare table).

### Taking photos

```bash
cd vision
.venv/bin/tcg-vision-engine capture desk-day-1 --lighting daylight --background playmat
```

| Key | Action |
| --- | --- |
| Space | Save the full-resolution frame as PNG, without the on-screen text |
| `s` / `f` / `o` | Cycle the sleeve / face / occlusion tag |
| `+` / `-` | Change the number of cards in view |
| `q` | Quit |

Set the tags to match the scene before saving. Move or rotate the cards between photos, because
near-identical photos add little. Use a new session name whenever the camera, its position or the
lighting changes. Running the same session name again continues it.

## Splits
- Split by **session**, never by frame, so near-identical frames cannot leak into the test set.
- Roughly 70% train, 15% validation, 15% test. The test sessions are fixed once and never trained on.

## Manifest
`<dataset dir>/<version>/manifest.json` is written by the capture command. Each session records its
`camera_id`, `lighting`, `background` and `split` (empty until splits are assigned). Each image
records its file, sha256, session, capture time, size and tags: `sleeve`, `occlusion`
(none/partial/overlap), `face` (up/down/mixed) and `card_count`.
Evaluation reports metrics per tag slice (see the Phase 1 checklist), never one blended score.

## Annotation tool
**(decide)**: CVAT or Label Studio run locally (nothing leaves the machine). Roboflow is faster,
but hosted, so it uploads your images.
