"""Offline tests for gate2/pilot/run_pilot.py (no docker needed).

    python3 -I tests/test_gate2_pilot.py   (from the repo root)
"""
import importlib.util, json, os, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "..", "gate2", "pilot")
spec = importlib.util.spec_from_file_location("run_pilot", os.path.join(P, "run_pilot.py"))
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
DESIGN = json.load(open(os.path.join(P, "design.json")))


class Guard(unittest.TestCase):
    def test_refuses_production(self):
        saved = rp.PROD_HOST_SHA, rp.PROD_ADDR_SHA
        rp.PROD_HOST_SHA, rp.PROD_ADDR_SHA = {rp._sha("prod-test-1")}, {rp._sha("192.0.2.7")}
        try:
            self.assertFalse(rp.guard_ok("prod-test-1", "", True, False)[0])
            self.assertFalse(rp.guard_ok("lab", "2: eth0 inet 192.0.2.7/32 scope global", True, False)[0])
            self.assertTrue(rp.guard_ok("lab", "2: eth0 inet 192.0.2.8/32", True, False)[0])
        finally:
            rp.PROD_HOST_SHA, rp.PROD_ADDR_SHA = saved
        self.assertFalse(rp.guard_ok("lab", "", False, False)[0])
        self.assertFalse(rp.guard_ok("lab", "", True, True)[0])
        self.assertTrue(rp.guard_ok("csc-lab-1", "inet 10.0.0.5/24", True, False)[0])


class Plan(unittest.TestCase):
    def test_sizes_and_admissibility(self):
        p = rp.plan(DESIGN, "verified")
        # 3 mechanisms x 2 rates = 6 design points, 2 anchors, actions 3/2/3, 6 repeats
        self.assertEqual(len({r["scenario"] for r in p}), 6)
        self.assertEqual(len(p), 2 * 2 * (3 + 2 + 3) * 6)
        self.assertTrue(all(rp.admissible(DESIGN, r["mechanism"], r["action"]) for r in p))
        self.assertFalse(any(r["mechanism"] == "partition" and r["action"] == "RESTART" for r in p))
        self.assertEqual(len({r["branch"] for r in p}), len(p))

    def test_order_is_seeded_and_arm_specific(self):
        a1, a2 = rp.plan(DESIGN, "verified"), rp.plan(DESIGN, "verified")
        self.assertEqual([r["branch"] for r in a1], [r["branch"] for r in a2])
        self.assertNotEqual([r["branch"] for r in a1], [r["branch"] for r in rp.plan(DESIGN, "reset")])


class Outcomes(unittest.TestCase):
    def test_clean_run(self):
        acks = [{"seq": i, "t": i * 0.1, "t_ack": i * 0.1 + 0.01, "ok": 1} for i in range(900)]
        o = rp.outcomes(acks, list(range(900)), 20.0, 90.0, 10)
        self.assertEqual((o["acked_lost"], o["rto_s"]), (0, 0.0))
        self.assertLess(o["unavailable_s"], 0.2)

    def test_outage_and_loss(self):
        acks = []
        for i in range(900):
            t = i * 0.1
            ok = 0 if 20.0 <= t < 32.0 else 1
            acks.append({"seq": i, "t": t, "t_ack": t + 0.01, "ok": ok})
        present = [a["seq"] for a in acks if a["ok"] and not (19.0 <= a["t"] < 20.0)]  # 10 acked writes lost
        o = rp.outcomes(acks, present, 20.0, 90.0, 10)
        self.assertEqual(o["acked_lost"], 10)
        self.assertAlmostEqual(o["rto_s"], 12.01, places=2)
        self.assertAlmostEqual(o["unavailable_s"], 11.91, delta=0.15)
        self.assertAlmostEqual(rp.objective(o, 90.0, 0), o["unavailable_s"] / 90 + 0.5)

    def test_never_recovers(self):
        acks = [{"seq": i, "t": i * 0.1, "t_ack": i * 0.1, "ok": int(i * 0.1 < 20)} for i in range(900)]
        o = rp.outcomes(acks, [a["seq"] for a in acks if a["ok"]], 20.0, 90.0, 10)
        self.assertAlmostEqual(o["rto_s"], 70.0)

    def test_fingerprint_hash_ignores_lsn(self):
        fp = {"leader": "pg1", "timeline": 1, "rows": 5, "max_seq": 5, "md5": "x",
              "replicas_streaming": 2, "lag_bytes": 0}
        self.assertEqual(rp.fingerprint_hash(dict(fp, lsn="0/1")), rp.fingerprint_hash(dict(fp, lsn="0/2")))
        self.assertNotEqual(rp.fingerprint_hash(fp), rp.fingerprint_hash(dict(fp, leader="pg2")))
        self.assertEqual(rp.fingerprint_hash(fp), rp.fingerprint_hash(dict(fp, timeline=3)))
        self.assertNotEqual(rp.fingerprint_hash(fp), rp.fingerprint_hash(dict(fp, md5="y")))


if __name__ == "__main__":
    unittest.main()
