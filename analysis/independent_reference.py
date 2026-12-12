#!/usr/bin/env python3
"""Independent-reference validation of evaluation procedures (Gate 1).

    python3 -I analysis/independent_reference.py <matrix-root> [<matrix-root> ...]
        --k-eval K --k-ref K [--prefix-exclusions] [--out-dir DIR] [--boot 2000]

QUESTION. Does a preference formed on one group of executions survive on a
DISJOINT group of executions of the same cell? The repeat mean of all
executions is NOT treated as ground truth: every procedure forms its verdict on
the evaluation group E only, and is scored against a reference group F that
shares no outcome observation with E.

PARTITIONS (prespecified, not chosen after looking). Inside each cell the
first K_eval + K_ref repeat indices (by repeat id) are split in every possible
way into E (size K_eval) and F (size K_ref). When K_eval == K_ref each
unordered split is scored in both directions. Cells that lack K_eval + K_ref
usable repeats for every action are skipped and counted.

DEPENDENCE. Partitions of one cell share data and are not independent. Every
rate is computed per cell first (averaged over that cell's partitions), and
every interval is a percentile bootstrap over CELLS, never over partitions.

PROCEDURES, all applied to E alone (lower J is better):
  single        forced winner from the first execution in E (one per action)
  mean          forced winner from the E means
  gap@q         declares the E-mean winner when its gap to the runner-up exceeds
                the q-quantile of all E gaps of the matrix (coverage curve)
  pooled        historical rule: gap > pooled Q95 of within-action |dJ| in E
  action        gap > Q95 of the winning action's within-action |dJ| in E
  pair          gap > Q95 of the two compared actions' within-action |dJ| in E
  welch         best vs every other action, two-sided Welch t, Holm, alpha .05
                (needs K_eval >= 2)
  mcb           Hsu-type multiple comparison with the best (minimisation),
                Bonferroni-approximated critical value over m-1 contrasts,
                pooled within-cell SD, alpha .05 (needs K_eval >= 2)
All bands are recomputed on E of the same partition, so no threshold sees F.

REFERENCE, on F alone:
  agree         chosen action is the F-mean best
  regret        F-mean(chosen) - min F-mean
  confirmed     chosen beats every other action on F (band: by > F pooled Q95;
                test: Welch two-sided, Holm, when K_ref >= 2)
  contradicted  some action beats the chosen one on F by the same standard
  inconclusive  neither
Rates for declaring procedures are conditional on declaring; coverage is the
share of (cell, partition) units where the procedure declares.

Read-only. Writes CSVs only under --out-dir.
"""
import argparse, collections, csv, itertools, json, math, os, random, sys

ALPHA = 0.05

# ---------- small numerics (no scipy) ----------
def _betacf(a, b, x):
    MAXIT, EPS, FPMIN = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > FPMIN else FPMIN); h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d; d = FPMIN if abs(d) < FPMIN else d
        c = 1.0 + aa / c; c = FPMIN if abs(c) < FPMIN else c
        d = 1.0 / d; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d; d = FPMIN if abs(d) < FPMIN else d
        c = 1.0 + aa / c; c = FPMIN if abs(c) < FPMIN else c
        d = 1.0 / d; de = d * c; h *= de
        if abs(de - 1.0) < EPS:
            break
    return h

def betainc(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1 - x) / b

def t_sf2(t, df):            # two-sided p-value
    if df <= 0 or math.isnan(t): return float("nan")
    return betainc(df / 2.0, 0.5, df / (df + t * t))

def t_quantile(p, df):       # upper quantile: P(T > q) = 1 - p
    lo, hi = 0.0, 1e3
    target = 2 * (1 - p)
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_sf2(mid, df) > target: lo = mid
        else: hi = mid
    return (lo + hi) / 2

def quantile(xs, p):         # same convention as the analysis scripts (linear)
    xs = sorted(xs)
    if not xs: return float("nan")
    k = (len(xs) - 1) * p; f = math.floor(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

def mean(xs): return sum(xs) / len(xs)

def var(xs):
    m = mean(xs); return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)

def welch_p(x, y):
    vx, vy = var(x) / len(x), var(y) / len(y)
    se = math.sqrt(vx + vy)
    if se == 0: return 0.0 if mean(x) != mean(y) else 1.0
    t = (mean(x) - mean(y)) / se
    df = (vx + vy) ** 2 / ((vx ** 2) / (len(x) - 1) + (vy ** 2) / (len(y) - 1)) if vx + vy > 0 else 1
    return t_sf2(t, df)

def holm_all_reject(ps):
    ps = sorted(ps); m = len(ps)
    return all(p <= ALPHA / (m - i) for i, p in enumerate(ps))

# ---------- data ----------
def load(root, exclude):
    cells = collections.defaultdict(lambda: collections.defaultdict(dict))
    mech = {}
    with open(os.path.join(root, "jobs.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                key = (r.get("scenario", ""), r["anchor"])
                rep = int(str(r["repeat"]).lstrip("r")); y = float(r["J_obs"])
            except (KeyError, ValueError):
                continue
            if r.get("branch") in exclude:
                continue
            cells[key][r["action"]][rep] = y
            mech[key] = r.get("fault_type") or "all"
    return cells, mech

def exclusions(root):
    p = os.path.join(root, "prefix_exclusions.json")
    if not os.path.exists(p): return set(), False
    with open(p, encoding="utf-8") as fh:
        d = json.load(fh)
    items = d.get("excluded_branches", d) if isinstance(d, dict) else d
    return set(items if isinstance(items, list) else []), True

def split_cells(root):
    import glob
    by = collections.defaultdict(set)
    for p in glob.glob(os.path.join(root, "*-a*", "anchor.json")):
        parts = os.path.basename(os.path.dirname(p)).split("-")
        if len(parts) != 4: continue
        try:
            with open(p, encoding="utf-8") as fh:
                by[(parts[0], parts[1])].add(json.load(fh)["hash"])
        except (KeyError, ValueError, OSError):
            continue
    return {k for k, v in by.items() if len(v) != 1}

# ---------- procedures ----------
def ranked(means):
    o = sorted(means.items(), key=lambda kv: (kv[1], kv[0]))
    return o[0][0], o[1][1] - o[0][1]

def within_diffs(group):
    return [abs(a - b) for a, b in itertools.combinations(group, 2)]

def evaluate_E(E, bands, gap_thresholds):
    """E: {action: [values]}. Returns {procedure: chosen action or None}."""
    acts = sorted(E)
    means = {a: mean(E[a]) for a in acts}
    best, gap = ranked(means)
    runner = sorted(acts, key=lambda a: (means[a], a))[1]
    out = {"single": ranked({a: E[a][0] for a in acts})[0], "mean": best}
    for q, thr in gap_thresholds.items():
        out[f"gap@{q:.2f}"] = best if gap > thr else None
    out["pooled"] = best if gap > bands["pooled"] else None
    out["action"] = best if gap > bands["per_action"][best] else None
    out["pair"] = best if gap > bands["pair"](best, runner) else None
    k = len(E[best])
    if k >= 2:
        ps = [welch_p(E[best], E[a]) for a in acts if a != best]
        others_worse = all(means[a] > means[best] for a in acts if a != best)
        out["welch"] = best if (others_worse and holm_all_reject(ps)) else None
        m = len(acts); df = m * (k - 1)
        s2 = sum(var(E[a]) for a in acts) / m
        crit = t_quantile(1 - ALPHA / (m - 1), df) * math.sqrt(2 * s2 / k)
        out["mcb"] = best if all(means[a] - means[best] > crit for a in acts if a != best) else None
    else:
        out["welch"] = out["mcb"] = "n/a"
    return out, gap

def reference(F, chosen, band_F):
    acts = sorted(F); means = {a: mean(F[a]) for a in acts}
    ref_best = min(acts, key=lambda a: (means[a], a))
    res = {"agree": int(chosen == ref_best), "regret": means[chosen] - means[ref_best]}
    others = [a for a in acts if a != chosen]
    res["conf_band"] = int(all(means[a] - means[chosen] > band_F for a in others))
    res["contra_band"] = int(any(means[chosen] - means[a] > band_F for a in others))
    if len(F[chosen]) >= 2:
        better = [a for a in others if means[a] < means[chosen]]
        worse = [a for a in others if means[a] > means[chosen]]
        res["conf_test"] = int(not better and holm_all_reject([welch_p(F[chosen], F[a]) for a in others]))
        res["contra_test"] = int(any(welch_p(F[chosen], F[a]) <= ALPHA / len(others) for a in better))
    else:
        res["conf_test"] = res["contra_test"] = None
    return res

# ---------- driver ----------
def partitions(n_use, ke, kr):
    idx = list(range(n_use)); out = []
    for E in itertools.combinations(idx, ke):
        rest = [i for i in idx if i not in E]
        for F in itertools.combinations(rest, kr):
            if len(E) + len(F) != n_use: continue
            out.append((E, F))
    return out

def run_matrix(root, ke, kr, strict, gap_qs):
    name = os.path.basename(root.rstrip("/"))
    excl, have_excl = exclusions(root) if strict else (set(), False)
    cells, mech = load(root, excl)
    splits = split_cells(root) if strict else set()
    n_use = ke + kr
    usable, skipped = {}, 0
    for key, acts in cells.items():
        if key in splits or len(acts) < 2: skipped += 1; continue
        if any(len(v) < n_use for v in acts.values()): skipped += 1; continue
        usable[key] = {a: [v[r] for r in sorted(v)[:n_use]] for a, v in acts.items()}
    parts = partitions(n_use, ke, kr)
    units = []   # one row per (cell, partition)
    for pi, (Ei, Fi) in enumerate(parts):
        Es = {key: {a: [vals[i] for i in Ei] for a, vals in acts.items()} for key, acts in usable.items()}
        Fs = {key: {a: [vals[i] for i in Fi] for a, vals in acts.items()} for key, acts in usable.items()}
        # bands from E only, pooled over the matrix
        per_action = collections.defaultdict(list); pooled = []
        for acts in Es.values():
            for a, g in acts.items():
                d = within_diffs(g); per_action[a] += d; pooled += d
        pa = {a: quantile(d, 0.95) for a, d in per_action.items()}
        bands = {"pooled": quantile(pooled, 0.95) if pooled else float("inf"),
                 "per_action": {a: (v if not math.isnan(v) else float("inf")) for a, v in pa.items()},
                 "pair": (lambda a, b: quantile(per_action[a] + per_action[b], 0.95)
                          if per_action[a] + per_action[b] else float("inf"))}
        # F band from F only
        fd = [x for acts in Fs.values() for g in acts.values() for x in within_diffs(g)]
        band_F = quantile(fd, 0.95) if fd else 0.0
        gaps = [ranked({a: mean(g) for a, g in acts.items()})[1] for acts in Es.values()]
        gthr = {q: quantile(gaps, q) for q in gap_qs}
        for key in usable:
            verdicts, gap = evaluate_E(Es[key], bands, gthr)
            for proc, chosen in verdicts.items():
                if chosen == "n/a": continue
                row = {"matrix": name, "cell": key, "partition": pi, "proc": proc,
                       "mech": mech.get(key, "all"), "gap": gap,
                       "pooled_resolved": int(verdicts["pooled"] is not None),
                       "declared": int(chosen is not None)}
                if chosen is not None:
                    row.update(reference(Fs[key], chosen, band_F))
                units.append(row)
    info = {"matrix": name, "cells_used": len(usable), "cells_skipped": skipped,
            "split_cells_dropped": len(splits), "prefix_exclusions_file": have_excl,
            "partitions_per_cell": len(parts), "k_eval": ke, "k_ref": kr}
    return units, info

def summarise(units, group_keys, rng, boot):
    """Per-cell averaging, then cluster bootstrap over cells."""
    groups = collections.defaultdict(list)
    for u in units: groups[tuple(u[k] for k in group_keys)].append(u)
    rows = []
    metrics = ["agree", "regret", "conf_band", "contra_band", "conf_test", "contra_test"]
    for g, us in sorted(groups.items(), key=lambda kv: str(kv[0])):
        by_cell = collections.defaultdict(list)
        for u in us: by_cell[(u["matrix"], u["cell"])].append(u)
        cells = list(by_cell)
        def stat(sample):
            n = sum(len(by_cell[c]) for c in sample)
            dec = [u for c in sample for u in by_cell[c] if u["declared"]]
            out = {"coverage": len(dec) / n if n else float("nan")}
            for m in metrics:
                vals = [u[m] for u in dec if u.get(m) is not None]
                out[m] = mean(vals) if vals else float("nan")
            return out
        point = stat(cells)
        bs = collections.defaultdict(list)
        for _ in range(boot):
            s = stat([rng.choice(cells) for _ in cells])
            for k, v in s.items():
                if not math.isnan(v): bs[k].append(v)
        row = dict(zip(group_keys, g)); row["cells"] = len(cells)
        row["units"] = len(us); row["declared_units"] = sum(u["declared"] for u in us)
        for k, v in point.items():
            row[k] = v
            row[k + "_lo"] = quantile(bs[k], 0.025) if bs[k] else float("nan")
            row[k + "_hi"] = quantile(bs[k], 0.975) if bs[k] else float("nan")
        rows.append(row)
    return rows

def write(path, rows):
    if not rows: return
    keys = list(rows[0])
    for r in rows:
        for k in r:
            if k not in keys: keys.append(k)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--k-eval", type=int, required=True)
    ap.add_argument("--k-ref", type=int, required=True)
    ap.add_argument("--strict-prefix", action="store_true",
                    help="drop prefix-split cells (anchor.json) and branches in prefix_exclusions.json")
    ap.add_argument("--out-dir", default="data/derived/gate1")
    ap.add_argument("--tag", default="")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261212)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    gap_qs = [0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8]
    units, infos = [], []
    for root in a.roots:
        u, info = run_matrix(root, a.k_eval, a.k_ref, a.strict_prefix, gap_qs)
        units += u; infos.append(info)
        print(json.dumps(info))
    if not units:
        sys.exit("no usable cells: every cell lacks k_eval + k_ref repeats per action")
    os.makedirs(a.out_dir, exist_ok=True)
    tag = a.tag or f"e{a.k_eval}r{a.k_ref}" + ("-strict" if a.strict_prefix else "")
    # 1. procedures overall and per matrix
    main_rows = summarise(units, ["matrix", "proc"], rng, a.boot)
    all_rows = summarise([dict(u, matrix="ALL") for u in units], ["matrix", "proc"], rng, a.boot)
    write(os.path.join(a.out_dir, f"EVALUATION_BASELINES_{tag}.csv"), all_rows + main_rows)
    # 2. strata: mechanism and gap tercile (tercile of the E gap within each matrix)
    by_m = collections.defaultdict(list)
    for u in units:
        if u["proc"] == "mean": by_m[u["matrix"]].append(u["gap"])
    terc = {m: (quantile(g, 1 / 3), quantile(g, 2 / 3)) for m, g in by_m.items()}
    for u in units:
        lo, hi = terc[u["matrix"]]
        u["gap_tercile"] = "low" if u["gap"] <= lo else ("mid" if u["gap"] <= hi else "high")
    strata = summarise(units, ["matrix", "proc", "mech"], rng, a.boot // 4) + \
             summarise(units, ["matrix", "proc", "gap_tercile"], rng, a.boot // 4)
    # 3. does the historical criterion predict stability? forced mean winner, split by pooled verdict
    pr = [dict(u, pooled_split=("resolved" if u["pooled_resolved"] else "unresolved"))
          for u in units if u["proc"] in ("mean", "single")]
    pred = summarise(pr, ["matrix", "proc", "pooled_split"], rng, a.boot) + \
           summarise([dict(u, matrix="ALL") for u in pr], ["matrix", "proc", "pooled_split"], rng, a.boot)
    write(os.path.join(a.out_dir, f"INDEPENDENT_REFERENCE_RESULTS_{tag}.csv"), pred + strata)
    write(os.path.join(a.out_dir, f"RUN_INFO_{tag}.csv"), infos)
    # console summary
    print(f"\n{'proc':<10} {'cover':>6} {'agree':>14} {'regret':>8} {'contra_b':>8} {'contra_t':>8} {'incl_b':>7}")
    for r in all_rows:
        inc = 1 - r["conf_band"] - r["contra_band"] if not math.isnan(r["conf_band"]) else float("nan")
        print(f"{r['proc']:<10} {r['coverage']:>6.3f} {r['agree']:>6.3f} [{r['agree_lo']:.2f},{r['agree_hi']:.2f}]"
              f" {r['regret']:>8.4f} {r['contra_band']:>8.3f} {r['contra_test']:>8.3f} {inc:>7.3f}")
    print("\nforced winner, split by the historical pooled verdict on E:")
    for r in pred:
        if r["matrix"] == "ALL":
            print(f"  {r['proc']:<7} {r['pooled_split']:<11} units {r['units']:>6}  agree {r['agree']:.3f}"
                  f" [{r['agree_lo']:.2f},{r['agree_hi']:.2f}]  regret {r['regret']:.4f}")
    print(f"\nwrote {a.out_dir}/*_{tag}.csv")
    return 0

if __name__ == "__main__":
    sys.exit(main())
