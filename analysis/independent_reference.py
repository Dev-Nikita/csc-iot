#!/usr/bin/env python3
"""Out-of-sample winner agreement of evaluation procedures (Gate 1).

    python3 -I analysis/independent_reference.py <matrix-root> [<matrix-root> ...]
        --k-eval K --k-ref K [--strict-prefix] [--cluster anchor|design-point]
        [--out-dir DIR] [--tag TAG] [--boot 2000] [--seed N]

QUESTION. Does a preference formed on one group of executions agree with the
winner on a DISJOINT group of executions of the same anchor? This is
out-of-sample winner agreement. It is not probability of correct selection: the
reference group is itself a noisy measurement, so neither group is ground truth,
and the repeat mean of all executions is never used.

PARTITIONS (fixed before looking). Inside each anchor the first
K_eval + K_ref repeats (by repeat id) are split in every possible way into an
evaluation group E (size K_eval) and a reference group F (size K_ref). Anchors
lacking K_eval + K_ref usable repeats for some action are skipped and counted.

WHAT SEES WHAT (the leakage rule, enforced by the code structure):
  * verdicts() receives the E values of every anchor of one matrix for one
    partition and nothing else. Every band, every gap quantile and every test
    statistic is computed inside it, from E only.
  * reference() receives one anchor's F values and the already-fixed choice.
    No quantity computed from F flows back into a verdict.
  * The gap quantile levels and alpha are constants of this file, not tuned.
  tests/test_independent_reference.py checks that changing every F value
  leaves every verdict unchanged.

DEPENDENCE. Splits of one anchor share data, and anchors of one design point
share a scenario. Rates are computed per anchor first (averaged over that
anchor's splits). Intervals are percentile bootstraps over clusters, stratified
by matrix: --cluster anchor resamples anchors; --cluster design-point resamples
(matrix, scenario) design points with all their anchors. A matrix without a
scenario column has one design point and cannot support design-point intervals;
it is reported and its intervals are left blank.

PROCEDURES, on E alone (lower J is better; m actions; k = |E| per action):
  single      forced winner of the first execution in E
  mean        forced winner of the E means
  gap@q       E-mean winner if its gap to the runner-up exceeds the q-quantile of
              the matrix's E gaps in this partition (fixed q grid)
  pooled      gap > pooled Q95 of within-action |dJ| in E (the declared rule)
  action      gap > Q95 of the winning action's within-action |dJ| in E
  pair        gap > Q95 of the two compared actions' within-action |dJ| in E
  welch       E-mean winner if, against every other action, a two-sided Welch t
              test rejects under Holm at alpha .05 and the winner's mean is
              strictly lower (needs k >= 2)
  mcb         Hsu-type multiple comparison with the best for minimisation:
              winner if mean_j - mean_best > c * s * sqrt(2/k) for every j, with s
              the pooled within-anchor SD (df = m(k-1)) and c the one-sided t
              quantile at alpha/(m-1) (Bonferroni approximation to Dunnett's
              constant, conservative) (needs k >= 2)
  welch_c, mcb_c
              the same, but abstaining whenever any group entering the test has
              zero sample variance in E. With k = 2 a zero variance means two
              identical executions; the unmodified tests treat it as an exact
              measurement (Welch p -> 0 if the means differ, MCB c*s -> 0), which
              is the mathematical limit but not a defensible inference.
Ties: a tie for the best E mean (or E value) yields no winner for every
declaring procedure (forced procedures then take the lexicographically first
action, and the tie is counted).

REFERENCE, on F alone:
  agree        chosen action is the F-mean winner (a tie in F counts as agreement
               for every tied action)
  regret       F-mean(chosen) - min F-mean, on the scale of J
  conf_*/contra_*  chosen beats / is beaten by another action on F, by the F
               pooled band (|F| >= 2) or by Welch with Bonferroni (|F| >= 2);
               undefined (blank) when |F| = 1
Also reported: the uniform-random agreement, i.e. the expected agreement of a
choice made uniformly at random among the m actions, scored the same way.
It is a reference line, not a model of what an unresolved comparison does.

Read-only. Writes CSVs only under --out-dir.
"""
import argparse, collections, csv, itertools, json, math, os, random, sys, glob

ALPHA = 0.05
GAP_QS = (0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8)

# ---------- numerics (standard library only) ----------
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
    lb = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
          + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1 - x) / b

def t_sf2(t, df):
    """Two-sided p-value of Student t with df degrees of freedom."""
    if df <= 0 or math.isnan(t): return float("nan")
    return betainc(df / 2.0, 0.5, df / (df + t * t))

def t_quantile(p, df):
    """q with P(T <= q) = p, for p > 0.5."""
    lo, hi = 0.0, 1e4
    target = 2 * (1 - p)
    for _ in range(300):
        mid = (lo + hi) / 2
        if t_sf2(mid, df) > target: lo = mid
        else: hi = mid
    return (lo + hi) / 2

def quantile(xs, p):
    xs = sorted(xs)
    if not xs: return float("nan")
    k = (len(xs) - 1) * p; f = math.floor(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

def mean(xs): return sum(xs) / len(xs)

def var(xs):
    m = mean(xs); return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)

def welch_p(x, y):
    """Two-sided Welch p. Zero combined variance: 0 if the means differ, else 1."""
    vx, vy = var(x) / len(x), var(y) / len(y)
    if vx + vy == 0:
        return 0.0 if mean(x) != mean(y) else 1.0
    t = (mean(x) - mean(y)) / math.sqrt(vx + vy)
    df = (vx + vy) ** 2 / ((vx ** 2) / (len(x) - 1) + (vy ** 2) / (len(y) - 1))
    return t_sf2(t, df)

def holm_all_reject(ps, alpha=ALPHA):
    ps = sorted(ps); m = len(ps)
    return all(p <= alpha / (m - i) for i, p in enumerate(ps))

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
            mech[key] = r.get("fault_type") or r.get("mechanism") or "all"
    return cells, mech

def exclusions(root):
    p = os.path.join(root, "prefix_exclusions.json")
    if not os.path.exists(p): return set(), False
    with open(p, encoding="utf-8") as fh:
        d = json.load(fh)
    items = d.get("excluded_branches", d) if isinstance(d, dict) else d
    return set(items if isinstance(items, list) else []), True

def split_cells(root):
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

# ---------- verdicts: E only ----------
def _ordered(scores):
    return sorted(scores.items(), key=lambda kv: (kv[1], kv[0]))

def within_diffs(g):
    return [abs(a - b) for a, b in itertools.combinations(g, 2)]

def verdicts(E_by_cell):
    """E_by_cell: {cell: {action: [E values]}} for ONE matrix and ONE partition.
    Returns {cell: (verdict dict, gap, flags)}. Nothing outside E enters here."""
    per_action = collections.defaultdict(list); pooled = []
    for acts in E_by_cell.values():
        for a, g in acts.items():
            d = within_diffs(g); per_action[a] += d; pooled += d
    INF = float("inf")
    band_pooled = quantile(pooled, 0.95) if pooled else INF
    band_action = {a: quantile(d, 0.95) for a, d in per_action.items() if d}
    def band_pair(a, b):
        d = per_action.get(a, []) + per_action.get(b, [])
        return quantile(d, 0.95) if d else INF
    gaps = {}
    for cell, acts in E_by_cell.items():
        o = _ordered({a: mean(g) for a, g in acts.items()})
        gaps[cell] = o[1][1] - o[0][1]
    gthr = {q: quantile(list(gaps.values()), q) for q in GAP_QS}
    out = {}
    for cell, E in E_by_cell.items():
        acts = sorted(E)
        means = {a: mean(E[a]) for a in acts}
        o = _ordered(means)
        best, gap = o[0][0], gaps[cell]
        runner = o[1][0]
        tie_mean = gap == 0
        first = _ordered({a: E[a][0] for a in acts})
        tie_single = first[0][1] == first[1][1]
        v = {"single": first[0][0], "mean": best}
        decl = (lambda ok: best if (ok and not tie_mean) else None)
        for q, thr in gthr.items():
            v[f"gap@{q:.2f}"] = decl(gap > thr)
        v["pooled"] = decl(gap > band_pooled)
        v["action"] = decl(gap > band_action.get(best, INF))
        v["pair"] = decl(gap > band_pair(best, runner))
        k = len(E[best]); zero_var = False
        if k >= 2:
            others = [a for a in acts if a != best]
            zero_var = any(var(E[a]) == 0 for a in acts)
            ps = [welch_p(E[best], E[a]) for a in others]
            strictly = all(means[a] > means[best] for a in others)
            w = strictly and holm_all_reject(ps)
            m = len(acts); df = m * (k - 1)
            s2 = sum(var(E[a]) for a in acts) / m
            crit = t_quantile(1 - ALPHA / (m - 1), df) * math.sqrt(2 * s2 / k)
            mc = all(means[a] - means[best] > crit for a in others)
            v["welch"] = best if w else None
            v["mcb"] = best if mc else None
            v["welch_c"] = best if (w and not zero_var) else None
            v["mcb_c"] = best if (mc and not zero_var) else None
        flags = {"tie_mean": int(tie_mean), "tie_single": int(tie_single),
                 "zero_var": int(zero_var)}
        out[cell] = (v, gap, flags)
    return out

# ---------- reference: F only, after the verdict is fixed ----------
def reference(F, chosen):
    acts = sorted(F); means = {a: mean(F[a]) for a in acts}
    lo = min(means.values())
    res = {"agree": int(means[chosen] == lo), "regret": means[chosen] - lo,
           "uniform_agree": sum(1 for a in acts if means[a] == lo) / len(acts)}
    others = [a for a in acts if a != chosen]
    kF = len(F[chosen])
    if kF >= 2:
        fd = [x for a in acts for x in within_diffs(F[a])]
        bandF = quantile(fd, 0.95)
        res["conf_band"] = int(all(means[a] - means[chosen] > bandF for a in others))
        res["contra_band"] = int(any(means[chosen] - means[a] > bandF for a in others))
        better = [a for a in others if means[a] < means[chosen]]
        res["conf_test"] = int(not better and
                               holm_all_reject([welch_p(F[chosen], F[a]) for a in others]))
        res["contra_test"] = int(any(welch_p(F[chosen], F[a]) <= ALPHA / len(others)
                                     for a in better))
    else:
        res.update(conf_band=None, contra_band=None, conf_test=None, contra_test=None)
    return res

# ---------- driver ----------
def partitions(n_use, ke, kr):
    idx = list(range(n_use)); out = []
    for E in itertools.combinations(idx, ke):
        rest = [i for i in idx if i not in E]
        for F in itertools.combinations(rest, kr):
            out.append((E, F))
    return out

def run_matrix(root, ke, kr, strict):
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
    units = []
    for pi, (Ei, Fi) in enumerate(parts):
        assert not set(Ei) & set(Fi)
        Es = {c: {a: [vals[i] for i in Ei] for a, vals in acts.items()} for c, acts in usable.items()}
        Fs = {c: {a: [vals[i] for i in Fi] for a, vals in acts.items()} for c, acts in usable.items()}
        V = verdicts(Es)
        for cell, (v, gap, flags) in V.items():
            pooled_res = int(v["pooled"] is not None)
            for proc, chosen in v.items():
                row = {"matrix": name, "src": name, "cell": cell, "dp": (name, cell[0]),
                       "partition": pi, "proc": proc, "mech": mech.get(cell, "all"),
                       "gap": gap, "pooled_resolved": pooled_res,
                       "declared": int(chosen is not None), "chosen": chosen, **flags}
                if chosen is not None:
                    row.update(reference(Fs[cell], chosen))
                units.append(row)
    dps = {u["dp"] for u in units}
    info = {"matrix": name, "anchors_used": len(usable), "anchors_skipped": skipped,
            "split_cells_dropped": len(splits), "prefix_exclusions_file": have_excl,
            "design_points": len(dps), "partitions_per_anchor": len(parts),
            "k_eval": ke, "k_ref": kr,
            "ties_mean": sum(u["tie_mean"] for u in units if u["proc"] == "mean"),
            "ties_single": sum(u["tie_single"] for u in units if u["proc"] == "single"),
            "zero_variance_units": sum(u["zero_var"] for u in units if u["proc"] == "mean")}
    return units, info

METRICS = ["agree", "regret", "uniform_agree", "conf_band", "contra_band",
           "conf_test", "contra_test"]

def summarise(units, group_keys, rng, boot, cluster):
    groups = collections.defaultdict(list)
    for u in units: groups[tuple(u[k] for k in group_keys)].append(u)
    rows = []
    for g, us in sorted(groups.items(), key=lambda kv: str(kv[0])):
        by_cell = collections.defaultdict(list)
        # Key by the SOURCE matrix, never by the group label: in the pooled
        # "ALL" rows two matrices reuse the same scenario and anchor ids, and
        # keying by the label merged d45's s01/a01 with b5's s01/a01 into one
        # anchor and one cluster, and collapsed the matrix strata into one.
        for u in us: by_cell[(u["src"], u["cell"])].append(u)
        # clusters, stratified by matrix
        clusters = collections.defaultdict(list)
        for (m, c) in by_cell:
            cid = (m, c) if cluster == "anchor" else (m, c[0])
            clusters[cid].append((m, c))
        strata = collections.defaultdict(list)
        for cid in clusters: strata[cid[0]].append(cid)
        degenerate = cluster == "design-point" and any(len(v) < 2 for v in strata.values())
        def stat(cells):
            n = sum(len(by_cell[c]) for c in cells)
            dec = [u for c in cells for u in by_cell[c] if u["declared"]]
            out = {"coverage": len(dec) / n if n else float("nan")}
            for m in METRICS:
                vals = [u[m] for u in dec if u.get(m) is not None]
                out[m] = mean(vals) if vals else float("nan")
            return out
        point = stat(list(by_cell))
        bs = collections.defaultdict(list)
        if not degenerate:
            for _ in range(boot):
                cells = []
                for cids in strata.values():
                    for _ in cids:
                        cells += clusters[rng.choice(cids)]
                for k, v in stat(cells).items():
                    if not math.isnan(v): bs[k].append(v)
        row = dict(zip(group_keys, g))
        row.update(anchors=len(by_cell), clusters=len(clusters), cluster=cluster,
                   units=len(us), declared_units=sum(u["declared"] for u in us))
        for k, v in point.items():
            row[k] = v
            row[k + "_lo"] = quantile(bs[k], 0.025) if bs[k] else float("nan")
            row[k + "_hi"] = quantile(bs[k], 0.975) if bs[k] else float("nan")
        rows.append(row)
    return rows

def write(path, rows):
    if not rows: return
    keys = []
    for r in rows:
        for k in r:
            if k not in keys: keys.append(k)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--k-eval", type=int, required=True)
    ap.add_argument("--k-ref", type=int, required=True)
    ap.add_argument("--strict-prefix", action="store_true",
                    help="drop prefix-split anchors (anchor.json) and branches in prefix_exclusions.json")
    ap.add_argument("--cluster", choices=("anchor", "design-point"), default="anchor")
    ap.add_argument("--out-dir", default="data/derived/gate1")
    ap.add_argument("--tag", default="")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261212)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    units, infos = [], []
    for root in a.roots:
        u, info = run_matrix(root, a.k_eval, a.k_ref, a.strict_prefix)
        units += u; infos.append(info); print(json.dumps(info))
    if not units:
        sys.exit("no usable anchors: every anchor lacks k_eval + k_ref repeats per action")
    os.makedirs(a.out_dir, exist_ok=True)
    tag = a.tag or (f"e{a.k_eval}r{a.k_ref}" + ("-strict" if a.strict_prefix else "")
                    + ("-dp" if a.cluster == "design-point" else ""))
    allu = [dict(u, matrix="ALL") for u in units]
    base = summarise(allu, ["matrix", "proc"], rng, a.boot, a.cluster) + \
           summarise(units, ["matrix", "proc"], rng, a.boot, a.cluster)
    write(os.path.join(a.out_dir, f"EVALUATION_BASELINES_{tag}.csv"), base)
    terc = {}
    for m in {u["matrix"] for u in units}:
        g = [u["gap"] for u in units if u["matrix"] == m and u["proc"] == "mean"]
        terc[m] = (quantile(g, 1 / 3), quantile(g, 2 / 3))
    for u in units:
        lo, hi = terc[u["matrix"]]
        u["gap_tercile"] = "low" if u["gap"] <= lo else ("mid" if u["gap"] <= hi else "high")
        u["pooled_split"] = "resolved" if u["pooled_resolved"] else "unresolved"
    pr = [u for u in units if u["proc"] in ("mean", "single")]
    pred = summarise([dict(u, matrix="ALL") for u in pr], ["matrix", "proc", "pooled_split"],
                     rng, a.boot, a.cluster) + \
           summarise(pr, ["matrix", "proc", "pooled_split"], rng, a.boot, a.cluster)
    strata = summarise(units, ["matrix", "proc", "mech"], rng, a.boot // 4, a.cluster) + \
             summarise(units, ["matrix", "proc", "gap_tercile"], rng, a.boot // 4, a.cluster)
    write(os.path.join(a.out_dir, f"INDEPENDENT_REFERENCE_RESULTS_{tag}.csv"), pred + strata)
    write(os.path.join(a.out_dir, f"RUN_INFO_{tag}.csv"), infos)

    def f(r, k):
        v = r.get(k, float("nan"))
        return "  n/a " if isinstance(v, float) and math.isnan(v) else f"{v:6.3f}"
    print(f"\nclusters for intervals: {a.cluster}, stratified by matrix")
    print(f"{'proc':<10} {'cover':>6} {'agree':>6} {'[95% CI]':>14} {'regret':>8} {'unif':>6} {'contra_b':>8}")
    for r in base:
        if r["matrix"] != "ALL": continue
        print(f"{r['proc']:<10} {f(r,'coverage')} {f(r,'agree')} [{f(r,'agree_lo')},{f(r,'agree_hi')}]"
              f" {r['regret']:>8.4f} {f(r,'uniform_agree')} {f(r,'contra_band')}")
    print("\nforced winner, split by the declared pooled verdict on E:")
    for r in pred:
        if r["matrix"] == "ALL":
            print(f"  {r['proc']:<7} {r['pooled_split']:<11} anchors {r['anchors']:>4} clusters {r['clusters']:>4}"
                  f"  agree {r['agree']:.3f} [{f(r,'agree_lo')},{f(r,'agree_hi')}]"
                  f"  regret {r['regret']:.4f} [{r['regret_lo']:.4f},{r['regret_hi']:.4f}]"
                  f"  uniform {r['uniform_agree']:.3f}")
    print(f"\nwrote {a.out_dir}/*_{tag}.csv")
    return 0

if __name__ == "__main__":
    sys.exit(main())
