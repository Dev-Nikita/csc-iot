#!/usr/bin/env python3
"""Per-action replay dispersion, and what an action-specific criterion would change.

    python3 -I analysis/action_dispersion.py <jobs.csv> [--alt-band pair|action]

SUPPLEMENTARY SENSITIVITY ANALYSIS. The preregistered criterion is the POOLED
band and nothing here replaces it. The question this answers is narrower: the
pooled band is a quantile of |J_obs(r_i,a) - J_obs(r_j,a)| over within-cell
repeat pairs of the SAME action, pooled across actions, and if the three actions
disperse differently then one pooled number is doing work for three
distributions. That is a real objection to the instrument and it is answered
with the data already recorded, not with new executions.

Three criteria are compared on the same cells:

  pooled    |mean gap| > Q95 of all within-action repeat-pair differences
  action    |mean gap| > Q95 of the pairs of the WINNING action alone
  pair      |mean gap| > Q95 of the pairs of the two actions being compared,
            pooled across those two only

A cell counts as resolved when the gap between the two best action means exceeds
the criterion. Disagreements are printed per cell so that an adverse result is
visible rather than summarised away.

Reads only jobs.csv. Writes nothing unless --out is given.
"""
import argparse
import collections
import csv
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def quantile(xs, p):
    """The same linear-interpolation quantile the band uses elsewhere."""
    if not xs:
        return float("nan")
    ys = sorted(xs)
    if len(ys) == 1:
        return ys[0]
    h = (len(ys) - 1) * p
    lo = int(h)
    hi = min(lo + 1, len(ys) - 1)
    return ys[lo] + (h - lo) * (ys[hi] - ys[lo])


def mean(xs):
    return sum(xs) / len(xs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs_csv")
    ap.add_argument("--out", help="write the per-cell table here (CSV)")
    ap.add_argument("--prefix-exclusions", dest="excl",
                    help="the matrix's prefix_exclusions.json. Cells whose "
                         "branches reconstructed more than one anchor state "
                         "are dropped before anything is computed: mixing "
                         "unlicensed with admissible anchors is the error this "
                         "analysis exists to avoid making elsewhere.")
    args = ap.parse_args()

    with open(args.jobs_csv, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh)]
    if not rows:
        sys.exit("REFUSED: no rows")

    drop = set()
    if args.excl:
        with open(args.excl, encoding="utf-8") as fh:
            doc = json.load(fh)
        for c in doc.get("split_cells", []):
            cell = c.get("cell", c)
            if isinstance(cell, (list, tuple)) and len(cell) >= 2:
                drop.add((str(cell[0]), str(cell[1])))
            elif isinstance(cell, str) and "-" in cell:
                a, b = cell.split("-")[:2]
                drop.add((a, b))
        print(f"dropping {len(drop)} cells that do not hold prefix identity, "
              f"under policy {doc.get('policy','unrecorded')}\n")

    # cell -> action -> [J_obs]
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        try:
            j = float(r["J_obs"])
        except (KeyError, ValueError):
            continue
        key = (r["scenario"], r["anchor"])
        if key in drop:
            continue
        cells[key][r["action"]].append(j)

    per_action = collections.defaultdict(list)
    for acts in cells.values():
        for a, vals in acts.items():
            per_action[a] += [abs(x - y) for x, y in itertools.combinations(vals, 2)]
    pooled = [d for ds in per_action.values() for d in ds]

    print(f"{len(cells)} cells, {len(rows)} branches, "
          f"{len(pooled)} within-action repeat pairs\n")
    print(f"{'action':<10} {'pairs':>7} {'median':>10} {'Q95':>10} {'max':>10}")
    for a in sorted(per_action):
        ds = per_action[a]
        print(f"{a:<10} {len(ds):>7} {quantile(ds,0.5):>10.6f} "
              f"{quantile(ds,0.95):>10.6f} {max(ds):>10.6f}")
    print(f"{'POOLED':<10} {len(pooled):>7} {quantile(pooled,0.5):>10.6f} "
          f"{quantile(pooled,0.95):>10.6f} {max(pooled):>10.6f}")

    band_pooled = quantile(pooled, 0.95)
    band_action = {a: quantile(ds, 0.95) for a, ds in per_action.items()}
    spread = (max(band_action.values()) / min(band_action.values())
              if band_action and min(band_action.values()) > 0 else float("nan"))
    print(f"\nratio of the widest to the narrowest action band: {spread:.3f}")
    print("This ratio is descriptive. There is no preregistered threshold on it "
          "and none is\nasserted here: it says how far one pooled number is "
          "standing in for three\ndistributions, and the classification counts "
          "below are what decides whether that\nmatters for any reported "
          "verdict.")

    out = []
    counts = collections.Counter()
    for key in sorted(cells):
        acts = cells[key]
        if len(acts) < 2:
            continue
        means = sorted(((mean(v), a) for a, v in acts.items()))
        gap = means[1][0] - means[0][0]
        winner = means[0][1]
        runner = means[1][1]
        pair_pairs = per_action.get(winner, []) + per_action.get(runner, [])
        crit = {
            "pooled": band_pooled,
            "action": band_action.get(winner, float("nan")),
            "pair": quantile(pair_pairs, 0.95),
        }
        verdict = {k: int(gap > v) for k, v in crit.items()}
        counts[tuple(verdict[k] for k in ("pooled", "action", "pair"))] += 1
        out.append({"scenario": key[0], "anchor": key[1], "winner": winner,
                    "runner_up": runner, "mean_gap": f"{gap:.6f}",
                    "band_pooled": f"{crit['pooled']:.6f}",
                    "band_action": f"{crit['action']:.6f}",
                    "band_pair": f"{crit['pair']:.6f}",
                    "resolved_pooled": verdict["pooled"],
                    "resolved_action": verdict["action"],
                    "resolved_pair": verdict["pair"]})

    n = len(out)
    for k in ("pooled", "action", "pair"):
        r = sum(o[f"resolved_{k}"] for o in out)
        print(f"  resolved under the {k:<6} criterion: {r} of {n}"
              f" = {r/n if n else float('nan'):.1%}")
    flips = sum(v for key, v in counts.items() if len(set(key)) > 1)
    print(f"  cells where the three criteria disagree: {flips} of {n}")
    print("  The pooled criterion is the preregistered one. The other two are "
          "reported\n  as sensitivity and do not replace it; a disagreement is "
          "a property of the\n  instrument, not a correction to the result.")

    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
        print(f"\nwrote {args.out} ({n} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
