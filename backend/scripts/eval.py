"""Phase 3 entrypoint: measure diff precision/recall on synthetic ground truth.

Generates N revision pairs (from CubiCasa annotations, or the bundled synthetic
sample), runs the Hungarian matcher + differ on each, and scores predicted
changes against the known ground truth. Prints a report and writes eval.json.

Usage:
    python scripts/eval.py --sample data/samples/synthetic --n 50
    python scripts/eval.py --data-root data/cubicasa5k --n 200 --seed 0
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from overlay.adapters import FloorplanAdapter
from overlay.data.cubicasa import CubiCasaSample, find_samples, load_ground_truth
from overlay.diff import diff_graphs
from overlay.diff.eval import evaluate
from overlay.graph import ElementGraph
from overlay.revision import default_config, generate_revision
from overlay.revision.generator import jitter_node

DEFAULT_DATA_ROOT = Path(__file__).resolve().parents[2] / "data" / "cubicasa5k"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "data" / "eval"


def _load_bases(args) -> list:
    if args.sample:
        _, base = load_ground_truth(CubiCasaSample(args.sample))
        return [base]
    samples = find_samples(args.data_root, limit=args.n)
    if not samples:
        print(f"error: no samples under {args.data_root}", file=sys.stderr)
        return []
    return [load_ground_truth(s)[1] for s in samples]


def _print_report(report) -> None:
    d = report.to_dict()
    o = d["overall"]
    print("\n" + "=" * 56)
    print(f"  DIFF EVAL  ({d['n_pairs']} pairs)")
    print("=" * 56)
    print(f"  overall   P={o['precision']:.3f}  R={o['recall']:.3f}  F1={o['f1']:.3f}"
          f"   (tp={o['tp']} fp={o['fp']} fn={o['fn']})")
    print(f"  attribute accuracy (modified): {d['attribute_accuracy']:.3f}")
    print("-" * 56)
    print(f"  {'by kind':<10} {'P':>6} {'R':>6} {'F1':>6}   tp/fp/fn")
    for k, v in d["by_kind"].items():
        print(f"  {k:<10} {v['precision']:>6.3f} {v['recall']:>6.3f} {v['f1']:>6.3f}"
              f"   {v['tp']}/{v['fp']}/{v['fn']}")
    print("-" * 56)
    print(f"  {'by type':<10} {'P':>6} {'R':>6} {'F1':>6}   tp/fp/fn")
    for k, v in d["by_type"].items():
        print(f"  {k:<10} {v['precision']:>6.3f} {v['recall']:>6.3f} {v['f1']:>6.3f}"
              f"   {v['tp']}/{v['fp']}/{v['fn']}")
    print("=" * 56)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", type=Path, help="Single base folder (reused across seeds)")
    ap.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    ap.add_argument("--n", type=int, default=50, help="Number of revision pairs")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--jitter", type=float, default=6.0,
                    help="Detection-noise sigma (px) applied to both versions")
    ap.add_argument("--sweep", action="store_true",
                    help="Also sweep detection noise to plot robustness")
    ap.add_argument("--no-compare-greedy", dest="compare_greedy",
                    action="store_false", help="Skip the greedy-baseline comparison")
    args = ap.parse_args()

    bases = _load_bases(args)
    if not bases:
        return 2

    adapter = FloorplanAdapter()
    cfg = adapter.diff_config()

    # Generate structural edits once, WITHOUT built-in jitter; detection noise
    # is added per-trial below so both matchers see identical inputs.
    revisions = []
    for i in range(args.n):
        base = bases[i % len(bases)]
        gen_cfg = default_config(seed=args.seed + i)
        gen_cfg.jitter_std = 0.0
        revisions.append(generate_revision(base, gen_cfg))

    def _noisy(graph: ElementGraph, std: float, salt: str, k: int) -> ElementGraph:
        """Independent detection of ``graph``: every element jittered by ~std px."""
        g = ElementGraph.from_dict(graph.to_dict())
        if std > 0:
            rng = random.Random(f"{args.seed}-{k}-{salt}-{std}")
            for n in g.nodes:
                jitter_node(n, rng, std)
        return g

    def run(strategy: str, std: float):
        # Model each revision as two INDEPENDENT noisy detections (A and B),
        # so unchanged elements differ by ~sqrt(2)*std and matching is contested.
        pairs = []
        for k, r in enumerate(revisions):
            a = _noisy(r.before, std, "A", k)
            b = _noisy(r.after, std, "B", k)
            pairs.append((r.changes, diff_graphs(a, b, cfg, strategy=strategy).changes))
        return evaluate(pairs)

    # Headline report at the nominal detection-noise level.
    hungarian = run("hungarian", args.jitter)
    print(f"\n[detection noise sigma = {args.jitter:.0f}px]")
    _print_report(hungarian)

    result = {"n_pairs": args.n, "jitter": args.jitter,
              "hungarian": hungarian.to_dict()}
    if args.compare_greedy:
        greedy = run("greedy", args.jitter)
        h, g = hungarian.overall, greedy.overall
        result["greedy"] = greedy.to_dict()
        print("\n  matcher comparison (overall):")
        print(f"    hungarian   P={h.precision:.3f} R={h.recall:.3f} F1={h.f1:.3f}")
        print(f"    greedy      P={g.precision:.3f} R={g.recall:.3f} F1={g.f1:.3f}")
        print(f"    -> Hungarian F1 gain: {h.f1 - g.f1:+.3f}")

    if args.sweep:
        levels = [0, 3, 6, 9, 12, 15]
        print("\n  robustness sweep (overall F1 vs detection noise):")
        print(f"    {'sigma_px':>8} {'hungarian':>10} {'greedy':>8} {'gain':>7}")
        sweep = []
        for std in levels:
            hf = run("hungarian", std).overall.f1
            gf = run("greedy", std).overall.f1
            sweep.append({"sigma": std, "hungarian_f1": round(hf, 4),
                          "greedy_f1": round(gf, 4)})
            print(f"    {std:>8} {hf:>10.3f} {gf:>8.3f} {hf - gf:>+7.3f}")
        result["sweep"] = sweep

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "eval.json").write_text(json.dumps(result, indent=2))
    print(f"\nwrote {args.out / 'eval.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
