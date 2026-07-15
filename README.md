# Overlay

**Automated change detection for floor-plan revisions.** Upload two versions of a
drawing; Overlay detects the structural elements in each, turns them into typed
graphs, diffs the graphs, and marks every **added / removed / modified** element
with revision clouds and a filterable changelog.

![Overlay comparing two revisions of an apartment plan — revision clouds over the drawings, changelog on the right](docs/overlay-split.png)

This is the *detect → structure → diff* pipeline used for engineering-drawing
revision control (Management-of-Change / MOC) in industrial AI. Floor plans are
the subject because labeled data — [CubiCasa5k](https://github.com/CubiCasa/CubiCasa5k)
— is freely available, but the problem is structurally identical to P&ID and
schematic diffing: **what changed between two drawings, and how?**

## How it works

```
two images  →  detect elements  →  typed graph  →  Hungarian match  →  changes
               YOLOv8 + classical   nodes + edges   (per element type)   +/–/~ JSON
```

1. **Detect.** A fine-tuned YOLOv8n recovers doors and windows (the movable
   elements MOC cares about); classical OpenCV recovers walls (Hough) and rooms
   (distance-transform + watershed).
2. **Structure.** Each drawing becomes a typed `ElementGraph` — nodes with
   `{type, bbox, polygon, attributes}` plus adjacency edges — serialized to JSON.
3. **Diff.** Nodes are matched *per type* with the **Hungarian algorithm**
   (optimal assignment, not greedy), then classified as added, removed, or
   modified (moved / resized), with position-vs-size attribution.

The **matching and diff core is domain-agnostic.** To point Overlay at circuit
or piping diagrams you swap the detector and the `adapters/` layer; the core is
untouched. This is enforced structurally — `overlay.diff` imports nothing
floor-plan-specific.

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

| Module (`backend/overlay/`) | Responsibility |
|---|---|
| `graph/` | Typed graph + JSON (de)serialization. Domain-agnostic. |
| `detection/` | Raster → graph. Classical walls/rooms + YOLOv8 openings, behind one pluggable `Detector` protocol. |
| `diff/` | Hungarian matching, change classification, precision/recall eval. Domain-agnostic. |
| `adapters/floorplan.py` | Floor-plan specifics: element types, render colors, adjacency edges, per-type tolerances. |
| `data/cubicasa.py` | CubiCasa5k loader + `model.svg` → ground-truth graph. |
| `revision/` | Synthetic revision generator: randomized edits + ground-truth change labels. |
| `api/` | FastAPI: two images in, diff JSON out. |

The `frontend/` is a Next.js + TypeScript + Tailwind viewer. Changes are drawn as
**revision clouds** — the scalloped outline drafters use to flag an edit — on a
separate interactive SVG layer (toggleable, never baked into the pixels), with a
filterable changelog and split / overlay modes.

## Results

**Diff accuracy** on 500 real CubiCasa plans, each turned into a synthetic
before/after pair with known edits and diffed as two *independent* detections
(σ = 2 px localization noise per side):

| | Precision | Recall | F1 |
|---|---|---|---|
| **Overall** | 0.993 | 1.000 | **0.997** |
| added / removed / modified | 1.00 / 1.00 / 0.99 | — | — |

Position-vs-size attribution on modified elements: **1.00**. A `--sweep` flag
characterizes graceful degradation as detection noise approaches the change
magnitude. Optimal Hungarian matching ties a greedy baseline on typical (sparse)
plans and strictly beats it in dense/contested clusters — it is the default
because it can never do worse.

> Reproduce: `python backend/scripts/eval.py --data-root data/cubicasa5k --n 500 --sweep`

**Detection accuracy** — node-level P/R for element extraction from the raster,
on held-out plans:

| element | Precision | Recall | F1 | detector |
|---|---|---|---|---|
| **door** | 0.89 | 0.84 | **0.86** | YOLOv8n (mAP50 0.81) |
| **window** | 0.80 | 0.84 | **0.82** | YOLOv8n |
| room | 0.12 | 0.06 | 0.09 | classical (heuristic) |
| wall | 0.03 | 0.74 | 0.06 | classical (over-segments) |

Openings are recovered reliably. Structure (walls/rooms) is a classical-CV
heuristic and the honest weak spot — robust segmentation wants a trained model
(CubiCasa's own approach), the documented next step. The `Detector` protocol
keeps every detector swappable.

> Train: `scripts/train_yolo.py` · score: `scripts/eval_detection.py`

## Run it

```bash
# backend — from repo root
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev]"
python backend/scripts/serve.py            # API on http://127.0.0.1:8000

# frontend — in another shell
cd frontend && npm install && npm run dev  # http://localhost:3000
```

The viewer ships pre-baked sample pairs, so the demo runs with one click — no
dataset download required. To diff your own drawings:

```bash
curl -X POST http://127.0.0.1:8000/api/diff -F before=@before.png -F after=@after.png
```

```bash
pytest backend                             # parser, detector, graph, diff, api
```

The full CubiCasa5k dataset (~5 GB) is only needed to retrain or re-run the eval;
a synthetic CubiCasa-format sample ships with the repo for tests.
