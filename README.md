# Overlay — Automated Change Detection for Floor-Plan Revisions

Upload two revisions of a floor plan ("before" / "after"); Overlay detects the
structural elements in each, turns them into typed graphs, diffs the graphs, and
highlights every **added / removed / modified** element with a filterable
changelog.

This mirrors the *detect → structure → diff* pipeline used for engineering
drawing revision control (Management-of-Change / MOC) in industrial AI. Floor
plans are used because labeled data ([CubiCasa5k](https://github.com/CubiCasa/CubiCasa5k))
is freely available; the change-detection problem is structurally identical to
P&ID / schematic diffing.

## Architecture

```mermaid
flowchart LR
  UI["Next.js viewer<br/>revision-cloud overlay + changelog"]
  EP["FastAPI<br/>POST /api/diff"]
  DET["Detection<br/>YOLOv8 openings +<br/>classical walls/rooms"]
  G["ElementGraph<br/>typed nodes + edges"]
  DIFF["Diff<br/>Hungarian match →<br/>added / removed / modified"]
  ADP["adapters/floorplan.py<br/>types · colors · adjacency · tolerances"]

  UI -->|two images| EP --> DET --> G --> DIFF -->|changes JSON| UI
  ADP -. domain specifics .-> DET
  ADP -. domain specifics .-> DIFF

  classDef core fill:#1b2b2b,stroke:#56C7D0,color:#e6e9ec;
  classDef adapter fill:#2a241a,stroke:#E3B341,color:#e6e9ec;
  class G,DIFF core;
  class ADP adapter;
```

The **matching/diffing core is domain-agnostic** — swap the detector and the
`adapters/` layer to point Overlay at circuit or piping diagrams; the core is
unchanged. (Design constraint, enforced by keeping `overlay.diff` free of any
floor-plan imports.)

### Backend layout (`backend/overlay/`)

| Module | Responsibility |
|---|---|
| `graph/` | Typed graph: `Node{id,type,bbox,polygon,attributes}`, `Edge{source,target,relation}`, JSON (de)serialization. Domain-agnostic. |
| `detection/` | Raster → graph. `ClassicalFloorplanDetector` (walls via Hough, rooms via distance-transform + watershed). Pluggable `Detector` protocol; YOLOv8 detector slots in for doors/windows. |
| `data/cubicasa.py` | CubiCasa5k loader + `model.svg` → ground-truth graph (also the base for synthetic revision generation and the diff-accuracy eval). |
| `adapters/floorplan.py` | Floor-plan specifics: element types, render colors, adjacency/connectivity edges. |
| `revision/` | Synthetic revision generator: randomized edits + ground-truth change labels (drives the diff eval). |
| `diff/` | Hungarian matching + change classification + precision/recall eval. Domain-agnostic. |
| `viz.py` | Draw a graph back onto its raster for visual validation. |
| `api/` | FastAPI: upload two images → diff JSON. |

The `frontend/` is a Next.js + TypeScript + Tailwind viewer that renders the
diff as color-coded revision clouds over the drawings, with a filterable
changelog and split / overlay modes.

## Results

Diff accuracy on **500 real CubiCasa plans**, each turned into a synthetic
before/after pair with known ground-truth edits, diffed as two *independent*
detections (σ = 2 px localization noise on each):

| | Precision | Recall | F1 |
|---|---|---|---|
| **Overall** | 0.993 | 1.000 | **0.997** |
| added / removed / modified | 1.00 / 1.00 / 0.99 | — | — |

Attribute accuracy (position vs. size, for modified elements): **1.00**.
A robustness sweep (`--sweep`) characterizes graceful degradation as detection
noise approaches the change magnitude. The optimal Hungarian matcher ties a
greedy baseline on typical (spatially sparse) plans and strictly dominates it in
dense/contested clusters — it is the default because it can never do worse.

*(Reproduce: `python backend/scripts/eval.py --data-root data/cubicasa5k --n 500 --sweep`.)*

### Detection accuracy (element extraction from raster)

Fine-tuned **YOLOv8n** for the precision-critical openings, node-level P/R vs.
ground truth on held-out plans:

| element | Precision | Recall | F1 | detector |
|---|---|---|---|---|
| **door** | 0.89 | 0.84 | **0.86** | YOLOv8n (mAP50 0.81) |
| **window** | 0.80 | 0.84 | **0.82** | YOLOv8n |
| room | 0.12 | 0.06 | 0.09 | classical (heuristic) |
| wall | 0.03 | 0.74 | 0.06 | classical (over-segments) |

Openings — the movable elements MOC change-detection cares about most — are
recovered reliably. Structure (walls/rooms) is a classical-CV heuristic and the
honest weak spot: robust wall/room segmentation wants a trained segmentation
model (CubiCasa's own approach), a documented next step. The `Detector` protocol
keeps every detector swappable. *(Train: `scripts/train_yolo.py`; score:
`scripts/eval_detection.py`.)*

## Status

- [x] **Phase 1 — Detection pipeline.** CubiCasa loader + SVG parser, classical
      wall/room detector, typed-graph JSON, visual validation overlay.
- [x] **Phase 2 — Synthetic revision generator.** Randomized edits
      (remove/move/resize/add) + ground-truth change labels; before/after/GT overlay.
- [x] **Phase 3 — Matching + diff.** Per-type Hungarian assignment, change
      classification, and precision/recall eval vs. synthetic ground truth (above).
- [x] **Real detection.** Fine-tuned YOLOv8 openings detector + fusion detector
      (`FloorplanDetector` = classical structure + learned openings).
- [x] **Phase 4 — FastAPI upload → diff.** `POST /api/diff` (two images → typed
      diff JSON), `/api/detect`, `/api/config`, `/api/health`.
- [x] **Phase 5 — Next.js viewer.** Split / overlay modes, color-coded
      **revision-cloud** highlights on an SVG layer, filterable changelog with
      hover-to-focus. Loads curated sample pairs or diffs two uploads live.
- [ ] Phase 6 — Polish, landing page, responsive, more samples.

### Frontend

A dark CAD "model-space" viewport (Next.js + TypeScript + Tailwind). Changes are
marked with **revision clouds** — the scalloped outline drafters use to flag a
change on an engineering drawing — color-coded green/red/amber for
added/removed/modified, drawn as a separate interactive SVG layer (toggleable,
never baked into pixels). Sample pairs are pre-baked static assets so the demo
runs with one click.

```bash
cd frontend && npm install && npm run dev   # http://localhost:3000
# (start the API first: python backend/scripts/serve.py)
```

## Quickstart

```bash
# from repo root
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev]"

# run the detector on a sample (or --sample <cubicasa folder>)
python backend/scripts/detect_one.py --sample data/samples/synthetic --out data/out
open data/out/synthetic.compare.png   # left = annotation, right = detection

# serve the API, then diff two floor plans
python backend/scripts/serve.py       # http://127.0.0.1:8000
curl -X POST http://127.0.0.1:8000/api/diff \
     -F before=@before.png -F after=@after.png

pytest backend           # unit tests (parser, detector, graph, diff, api)
```

The full CubiCasa5k dataset (~5 GB) downloads to `data/cubicasa5k/`; it is not
required to run the code (a synthetic CubiCasa-format sample ships for tests).
