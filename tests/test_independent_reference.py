"""Unit tests for analysis/independent_reference.py (standard library only).

    python3 -I tests/test_independent_reference.py   (from the repo root)
"""
import csv, importlib.util, os, random, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location(
    "independent_reference", os.path.join(HERE, "..", "analysis", "independent_reference.py"))
ir = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(ir)


def synthetic(path, n_scen=4, n_anch=5, reps=3, seed=1, override=None):
    rng = random.Random(seed)
    rows = []
    for s in range(1, n_scen + 1):
        for a in range(1, n_anch + 1):
            mu = {"NO_OP": 0.30, "REROUTE": 0.30 + rng.choice([0.0, 0.004, 0.05]),
                  "THROTTLE": 0.40}
            for act, m in mu.items():
                for r in range(1, reps + 1):
                    y = m + rng.gauss(0, 0.01)
                    if override: y = override(s, a, act, r, y)
                    rows.append({"branch": f"s{s:02d}-a{a:02d}-{act}-r{r:02d}",
                                 "scenario": f"s{s:02d}", "anchor": f"a{a:02d}",
                                 "action": act, "repeat": f"r{r:02d}", "J_obs": repr(y)})
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, "jobs.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


class Numerics(unittest.TestCase):
    def test_t_quantiles_match_tables(self):
        for p, df, q in [(0.975, 4, 2.776), (0.95, 10, 1.812), (0.975, 3, 3.182),
                         (0.975, 1000, 1.962), (0.9875, 3, 4.177)]:
            self.assertAlmostEqual(ir.t_quantile(p, df), q, delta=2e-3)

    def test_welch_known_value(self):
        # t = -3.674, df = 4 -> two-sided p = 0.0213
        self.assertAlmostEqual(ir.welch_p([1, 2, 3], [4, 5, 6]), 0.0213, delta=5e-4)

    def test_welch_unequal_variance(self):
        # x var 1, y var 16, n 3 each: t = -3/sqrt(17/3) = -1.260, Welch df = 2.235
        p = ir.welch_p([1, 2, 3], [1, 5, 9])
        self.assertTrue(0.30 < p < 0.36, p)

    def test_holm(self):
        self.assertTrue(ir.holm_all_reject([0.01, 0.04]))
        self.assertFalse(ir.holm_all_reject([0.03, 0.04]))


class Verdicts(unittest.TestCase):
    def test_tie_for_best_declares_nothing(self):
        E = {("s", "a"): {"A": [1.0, 1.2], "B": [1.1, 1.1], "C": [5.0, 5.1]}}
        v, gap, flags = ir.verdicts(E)[("s", "a")]
        self.assertEqual(gap, 0.0)
        self.assertEqual(flags["tie_mean"], 1)
        for p in ("pooled", "action", "pair", "welch", "mcb", "welch_c", "mcb_c"):
            self.assertIsNone(v[p], p)

    def test_zero_variance_conservative_variants_abstain(self):
        E = {("s", "a"): {"A": [1.0, 1.0], "B": [2.0, 2.0], "C": [3.0, 3.0]}}
        v, _, flags = ir.verdicts(E)[("s", "a")]
        self.assertEqual(flags["zero_var"], 1)
        self.assertEqual(v["welch"], "A")       # the mathematical limit
        self.assertEqual(v["mcb"], "A")
        self.assertIsNone(v["welch_c"])         # the defensible reading
        self.assertIsNone(v["mcb_c"])

    def test_mcb_depends_on_noise(self):
        tight = {("s", "a"): {"A": [1.00, 1.01], "B": [2.00, 2.01], "C": [2.00, 2.02]}}
        loose = {("s", "a"): {"A": [0.5, 1.5], "B": [1.0, 3.0], "C": [1.5, 2.5]}}
        self.assertEqual(ir.verdicts(tight)[("s", "a")][0]["mcb"], "A")
        self.assertIsNone(ir.verdicts(loose)[("s", "a")][0]["mcb"])

    def test_verdicts_take_only_E(self):
        import inspect
        self.assertEqual(list(inspect.signature(ir.verdicts).parameters), ["E_by_cell"])


class NoLeakage(unittest.TestCase):
    def test_changing_reference_values_leaves_verdicts_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "m1"), os.path.join(d, "m2")
            synthetic(a, seed=7)
            # identical except every third repeat, which is F in partition E=(0,1)
            synthetic(b, seed=7, override=lambda s, an, act, r, y: (y * 37.0 + 5.0) if r == 3 else y)
            ua, _ = ir.run_matrix(a, 2, 1, False)
            ub, _ = ir.run_matrix(b, 2, 1, False)
            pa = ir.partitions(3, 2, 1)
            target = [i for i, (E, F) in enumerate(pa) if F == (2,)]
            self.assertEqual(len(target), 1)
            key = lambda u: (u["cell"], u["proc"])
            va = {key(u): (u["declared"], u["chosen"]) for u in ua if u["partition"] == target[0]}
            vb = {key(u): (u["declared"], u["chosen"]) for u in ub if u["partition"] == target[0]}
            self.assertEqual(va, vb)
            # and the reference outcome did change, so the test has teeth
            ra = [u.get("regret") for u in ua if u["partition"] == target[0] and u["proc"] == "mean"]
            rb = [u.get("regret") for u in ub if u["partition"] == target[0] and u["proc"] == "mean"]
            self.assertNotEqual(ra, rb)

    def test_partitions_are_disjoint(self):
        for E, F in ir.partitions(6, 3, 3):
            self.assertFalse(set(E) & set(F))
        self.assertEqual(len(ir.partitions(6, 3, 3)), 20)
        self.assertEqual(len(ir.partitions(3, 2, 1)), 3)


class Bootstrap(unittest.TestCase):
    def test_design_point_clusters_are_counted(self):
        with tempfile.TemporaryDirectory() as d:
            m = os.path.join(d, "m"); synthetic(m, n_scen=4, n_anch=5)
            u, info = ir.run_matrix(m, 2, 1, False)
            self.assertEqual(info["design_points"], 4)
            rows = ir.summarise([x for x in u if x["proc"] == "mean"], ["matrix", "proc"],
                                random.Random(1), 50, "design-point")
            self.assertEqual(rows[0]["clusters"], 4)
            self.assertEqual(rows[0]["anchors"], 20)
            self.assertFalse(rows[0]["agree_lo"] != rows[0]["agree_lo"])  # not NaN


class PooledRows(unittest.TestCase):
    def test_two_matrices_with_the_same_ids_stay_apart(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "ma"), os.path.join(d, "mb")
            synthetic(a, n_scen=3, n_anch=4, seed=1); synthetic(b, n_scen=2, n_anch=4, seed=2)
            ua, _ = ir.run_matrix(a, 2, 1, False); ub, _ = ir.run_matrix(b, 2, 1, False)
            pooled = [dict(u, matrix="ALL") for u in ua + ub if u["proc"] == "mean"]
            r_anchor = ir.summarise(pooled, ["matrix", "proc"], random.Random(1), 20, "anchor")[0]
            r_dp = ir.summarise(pooled, ["matrix", "proc"], random.Random(1), 20, "design-point")[0]
            self.assertEqual(r_anchor["anchors"], 12 + 8)
            self.assertEqual(r_anchor["clusters"], 20)
            self.assertEqual(r_dp["clusters"], 3 + 2)


if __name__ == "__main__":
    unittest.main()
