#!/usr/bin/env python3
"""Recompute the resolvability decomposition from the records. Verification only.

    python3 -I scripts/verify_decomposition.py <matrix-root> [...] [--write-filtered DIR]

A matrix root holds matrix.json, jobs.csv and the per-branch directories (the
raw tree, or the published package, which carries anchor.json per branch).

Rules are the ones the reported tables use (analysis/value_of_protocol.py):

  band        pooled Q95 of |J_obs(r_i,a) - J_obs(r_j,a)| over within-cell
              repeat pairs of the SAME action
  R           winner of the mean over ALL repeats; resolved when the gap to the
              runner-up exceeds the band
  S           winner of the FIRST repeat alone (lowest repeat index)
  tie rule    sort by (value, action name)
  split       the cell's branches recorded more than one anchor hash

Four things are printed per matrix and in total:

  1. counts with and without the split cells -- the 436/890 and 423/877 claim
  2. k_t, the number of actions within the band of the best MEAN at each anchor,
     and the uniform-random expected CRA, sum(k_t/3)/|T| -- the floor of the
     tie-aware metric, on the same mean scale evaluate.py scores CRA on
  3. SELF-INCLUSION. S is the first repeat and R is the mean of all repeats, so
     S is one of the observations R averages. The 2-of-454 agreement in
     Table III is therefore partly mechanical. This recomputes it with R taken
     over the OTHER repeats only (leave the first one out), on the anchors that
     mean resolves, and prints both side by side.
  4. with --write-filtered DIR, a copy of each jobs.csv without the split cells,
     so evaluate.py can be re-run on identity-preserving anchors only:
       python3 -I analysis/evaluate.py <b5> <b5>/jobs.csv --delta 0.10 \\
         --transfer-root <d45> --transfer-only-listed \\
         --transfer-jobs DIR/d45-matrix-v1.jobs.csv

Read-only unless --write-filtered is given. A disagreement with the manuscript
is a finding, not a rounding error.
"""
import argparse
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


def winner(scores):
    ordered = sorted(scores.items(), key=lambda kv: (kv[1], kv[0]))
    best = ordered[0]
    second = ordered[1][1] if len(ordered) > 1 else None
    return best[0], best[1], second


def split_cells(root):
    by_cell = collections.defaultdict(set)
    seen = 0
    for p in sorted(glob.glob(os.path.join(root, "*-a*", "anchor.json"))):
        name = os.path.basename(os.path.dirname(p))
        parts = name.split("-")
        if len(parts) != 4:
            continue
        try:
            with open(p, encoding="utf-8") as fh:
                by_cell[(parts[0], parts[1])].add(json.load(fh)["hash"])
            seen += 1
        except (KeyError, ValueError, OSError):
            continue
    return {k for k, v in by_cell.items() if len(v) != 1}, seen


def load(root):
    with open(os.path.join(root, "jobs.csv"), newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    skipped = 0
    for r in rows:
        # Parse before touching the defaultdict: a row without a usable J_obs
        # (an aborted branch) must not leave an empty action list behind.
        try:
            obs = (int(str(r["repeat"]).lstrip("r")), float(r["J_obs"]))
            key, act = (r["scenario"], r["anchor"]), r["action"]
        except (KeyError, ValueError):
            skipped += 1
            continue
        cells[key][act].append(obs)
    return rows, cells, skipped


def band_of(cells):
    d = []
    for acts in cells.values():
        for obs in acts.values():
            vals = [v for _, v in obs]
            d += [abs(x - y) for x, y in itertools.combinations(vals, 2)]
    return quantile(d, 0.95)


def analyse(cells, band):
    out = collections.Counter()
    kt = collections.Counter()
    rand = []
    for acts in cells.values():
        if len(acts) < 2:
            continue
        means = {a: mean([v for _, v in o]) for a, o in acts.items()}
        R, rb, rs = winner(means)
        resolved = (rs - rb) > band
        out["resolved" if resolved else "unresolved"] += 1
        k = sum(1 for m in means.values() if m - rb <= band)
        kt[k] += 1
        rand.append(k / len(means))
        first = {a: min(o)[1] for a, o in acts.items()}
        S, _, _ = winner(first)
        if resolved:
            out["S!=R (S inside R)"] += int(S != R)
        rest = {a: [v for r, v in o if r != min(o)[0]] for a, o in acts.items()}
        if all(rest.values()):
            loo = {a: mean(v) for a, v in rest.items()}
            Rl, lb, ls = winner(loo)
            if (ls - lb) > band:
                out["resolved, R without S"] += 1
                out["S!=R (S left out)"] += int(S != Rl)
    return out, kt, (mean(rand) if rand else float("nan"))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--write-filtered", dest="wf")
    args = ap.parse_args()
    T = collections.Counter()
    for root in args.roots:
        name = os.path.basename(root.rstrip("/"))
        rows, cells, skipped = load(root)
        splits, n_hash = split_cells(root)
        band = band_of(cells)
        a, kt, rnd = analyse(cells, band)
        kept = {c: v for c, v in cells.items() if c not in splits}
        band2 = band_of(kept)
        a2, kt2, rnd2 = analyse(kept, band2)
        print(f"\n== {name}")
        print(f"   anchors {len(cells)}   split {len(splits)}   anchor.json read {n_hash}"
              f"   jobs rows {len(rows)}, without usable repeat/J_obs {skipped}")
        print(f"   band {band:.6f}   resolved {a['resolved']}   unresolved {a['unresolved']}")
        print(f"   without the split cells: band {band2:.6f}   resolved {a2['resolved']}"
              f"   unresolved {a2['unresolved']}   of {len(kept)}")
        print(f"   k_t (actions within the band of the best mean):"
              f"  1:{kt[1]}  2:{kt[2]}  3:{kt[3]}")
        print(f"   uniform-random expected CRA_eta = {rnd:.3f}"
              f"   (without split cells {rnd2:.3f})")
        print(f"   S vs R, S inside R:  {a['S!=R (S inside R)']} of {a['resolved']} resolved differ")
        print(f"   S vs R, S left out:  {a['S!=R (S left out)']} of "
              f"{a['resolved, R without S']} resolved-without-S differ")
        if n_hash == 0:
            print("   NOTE: no anchor.json found, so 'split 0' is absence, not measurement.")
        for k in ("resolved", "unresolved"):
            T[k] += a[k]; T[k + "_x"] += a2[k]
        T["anchors"] += len(cells); T["split"] += len(splits)
        T["S_in"] += a["S!=R (S inside R)"]; T["S_out"] += a["S!=R (S left out)"]
        T["res_loo"] += a["resolved, R without S"]
        if args.wf:
            os.makedirs(args.wf, exist_ok=True)
            dest = os.path.join(args.wf, f"{name}.jobs.csv")
            keep = [r for r in rows if (r["scenario"], r["anchor"]) not in splits]
            with open(dest, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0]))
                w.writeheader(); w.writerows(keep)
            print(f"   wrote {dest}  ({len(rows) - len(keep)} rows of split cells dropped)")
    print(f"\nTOTAL  anchors {T['anchors']}  split {T['split']}")
    print(f"  resolved / unresolved                  {T['resolved']} / {T['unresolved']}")
    print(f"  without split cells                    {T['resolved_x']} / {T['unresolved_x']}"
          f"  of {T['anchors'] - T['split']}")
    print(f"  S differs from R, S inside R           {T['S_in']} of {T['resolved']}")
    print(f"  S differs from R, S left out of R      {T['S_out']} of {T['res_loo']}")
    print("\nThe manuscript states 454 / 436, 423 of 877 without the split cells, and\n"
          "2 of 454 for S against R with S inside R. The left-out line is new and is\n"
          "the one that answers the self-inclusion objection.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
