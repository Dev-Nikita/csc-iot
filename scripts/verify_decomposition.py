#!/usr/bin/env python3
"""Recompute the resolvability decomposition from the records. Verification only.

    python3 -I scripts/verify_decomposition.py <matrix-root> [<matrix-root> ...]

A matrix root holds matrix.json, jobs.csv and the per-branch directories (the
raw tree, or the published package, which carries anchor.json per branch).

This exists because an earlier verification note printed cell and exclusion
counts and called that a check of the decomposition. It was not: it never
computed a band, never ranked the actions, and never classified an anchor. This
script does the three things the claim rests on, with the same rules the
reported tables use:

  band        pooled Q95 of |J_obs(r_i,a) - J_obs(r_j,a)| over within-cell
              repeat pairs of the SAME action, pooled across actions
  resolved    the gap between the two best action means exceeds the band
  split       the cell's branches reconstruct more than one anchor state, read
              from anchor.json hashes alone -- the criterion that cannot see
              J_obs

It prints the band with and without the split cells, the counts, and the
all-within-band share, which is the floor of the tie-aware CRA: at an anchor
where every action lies within the band of the best, equation (10) credits any
choice, so every method scores a hit there.

Nothing is written. Read-only.
"""
import collections
import csv
import glob
import itertools
import json
import os
import sys


def quantile(xs, p):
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


def branch_pattern(root):
    for pat in ("*-a*", "[as]*-*", "a*"):
        if glob.glob(os.path.join(root, pat)):
            return pat
    return "*-a*"


def anchor_state_hash(path):
    """Whatever anchor.json records as the reconstructed state, hashed stably."""
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    for key in ("prefix_hash", "state_hash", "anchor_hash"):
        if isinstance(doc.get(key), str):
            return doc[key]
    state = doc.get("state", doc)
    return json.dumps(state, sort_keys=True, separators=(",", ":"))


def cell_of(branch_name):
    """`c01-a02-NO_OP-r01` or `s003-a012-REROUTE-r2` -> (scenario, anchor)."""
    parts = branch_name.split("-")
    return (parts[0], parts[1]) if len(parts) >= 2 else (branch_name, "")


def split_cells(root):
    pat = branch_pattern(root)
    by_cell = collections.defaultdict(set)
    seen = 0
    for d in sorted(glob.glob(os.path.join(root, pat))):
        p = os.path.join(d, "anchor.json")
        if not os.path.isfile(p):
            continue
        seen += 1
        by_cell[cell_of(os.path.basename(d))].add(anchor_state_hash(p))
    return {c for c, h in by_cell.items() if len(h) > 1}, seen, len(by_cell)


def classify(cells, band):
    res = unres = 0
    allwithin = 0
    for acts in cells.values():
        if len(acts) < 2:
            continue
        ms = sorted(mean(v) for v in acts.values())
        if ms[1] - ms[0] > band:
            res += 1
        else:
            unres += 1
        if ms[-1] - ms[0] <= band:
            allwithin += 1
    return res, unres, allwithin


def band_of(cells):
    diffs = []
    for acts in cells.values():
        for vals in acts.values():
            diffs += [abs(x - y) for x, y in itertools.combinations(vals, 2)]
    return quantile(diffs, 0.95), len(diffs)


def main(roots):
    grand = collections.Counter()
    print(f"{'matrix':<16} {'cells':>6} {'split':>6} {'band':>9} "
          f"{'resolved':>9} {'unresol':>8} {'all-within':>11}")
    for root in roots:
        with open(os.path.join(root, "jobs.csv"), newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        cells = collections.defaultdict(lambda: collections.defaultdict(list))
        for r in rows:
            try:
                cells[(r["scenario"], r["anchor"])][r["action"]].append(float(r["J_obs"]))
            except (KeyError, ValueError):
                continue
        splits, n_anchor_files, n_cells_seen = split_cells(root)
        band, n_pairs = band_of(cells)
        res, unres, allw = classify(cells, band)
        name = os.path.basename(root)
        print(f"{name:<16} {len(cells):>6} {len(splits):>6} {band:>9.6f} "
              f"{res:>9} {unres:>8} {allw:>11}")
        kept = {c: a for c, a in cells.items() if c not in splits}
        band2, _ = band_of(kept)
        res2, unres2, allw2 = classify(kept, band2)
        print(f"{'  without splits':<16} {len(kept):>6} {0:>6} {band2:>9.6f} "
              f"{res2:>9} {unres2:>8} {allw2:>11}")
        if n_anchor_files == 0:
            print("  NOTE: no anchor.json found under this root, so the split "
                  "count is 0 by absence,\n        not by measurement. Point "
                  "this at the raw tree or the published package.")
        grand["cells"] += len(cells); grand["split"] += len(splits)
        grand["res"] += res; grand["unres"] += unres
        grand["res_x"] += res2; grand["unres_x"] += unres2
        grand["allw"] += allw
    print(f"\nTOTAL over {len(roots)} matrices")
    print(f"  anchors                         {grand['cells']}")
    print(f"  split (prefix identity failed)  {grand['split']}")
    print(f"  resolved   / unresolved         {grand['res']} / {grand['unres']}")
    print(f"  with the split cells dropped    {grand['res_x']} / {grand['unres_x']}"
          f"  over {grand['cells'] - grand['split']} admissible")
    print(f"  all actions within the band     {grand['allw']}"
          f"  <- the floor of tie-aware CRA on these anchors")
    print("\nThe paper's aggregate is resolved + unresolved over all anchors. The\n"
          "decomposition it now reports is the third line against the fourth. A\n"
          "disagreement with the manuscript is a finding, not a rounding error.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
