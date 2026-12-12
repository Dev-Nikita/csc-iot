#!/usr/bin/env python3
"""Gate 2 PostgreSQL HA pilot runner. LAB VM ONLY.

    python3 run_pilot.py --dry-run                 # print the plan, touch nothing
    python3 run_pilot.py --check                   # lab guard + docker + images
    python3 run_pilot.py --arm verified --out out  # run one arm
    python3 run_pilot.py --arm reset --out out

Each branch: a cluster state (verified arm: restored from a captured anchor and
checked against its fingerprint; reset arm: bootstrapped fresh with the same
warm-up, fingerprint recorded but not enforced), an acknowledged-write workload,
one fault on the leader at fault_at_s, one recovery action decision_delay_s
later, a horizon, and measured outcomes. Results go to <out>/<arm>/jobs.csv in
the format analysis/independent_reference.py reads (branch, scenario, anchor,
action, repeat, J_obs) plus every outcome column.

The verified arm's abort rule: a restored branch whose fingerprint differs from
its anchor's is aborted before the fault, re-attempted once from the same
anchor, and excluded (and counted) if it differs again. That rule is fixed here,
before any comparative result exists.
"""
import argparse, csv, hashlib, json, os, random, re, socket, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = "pgpilot"
NODES = ("pg1", "pg2", "pg3")
SEQ_BASE = 1_000_000
ALPINE = "alpine:3.20.3"

# ---------------- pure functions (unit-tested) ----------------
# The production host's name and address are compared by SHA-256 so that the
# public archive does not carry them.
PROD_HOST_SHA = {"fc1ff587cd8364f2a185494b23c8cc7ffb4f5269dd9318f0d0d5964e68a42fb2"}
PROD_ADDR_SHA = {"429ce069d60ce90311c65cd211baef7653504ad3d3469cf56dc6093cb97270c3"}

def _sha(s): return hashlib.sha256(s.encode()).hexdigest()

def guard_ok(hostname, addresses, marker_exists, analysis_tree_exists):
    if _sha(hostname) in PROD_HOST_SHA: return False, "this is the production host"
    for tok in re.findall(r"[0-9a-fA-F:.]+", addresses):
        if _sha(tok.split("/")[0]) in PROD_ADDR_SHA: return False, "production address present"
    if not marker_exists: return False, "/etc/csc-lab-vm is absent"
    if analysis_tree_exists: return False, "the analysis data tree is on this machine"
    return True, "ok"

def plan(design, arm):
    """All branches of one arm, in a seeded random execution order."""
    rows, dp = [], 0
    for mech in sorted(design["mechanisms"]):
        for rate in design["rates_per_s"]:
            dp += 1
            for an in range(1, design["anchors_per_design_point"] + 1):
                for act in design["mechanisms"][mech]["actions"]:
                    for r in range(1, design["repeats"] + 1):
                        rows.append({"arm": arm, "scenario": f"d{dp:02d}", "mechanism": mech,
                                     "rate": rate, "anchor": f"a{an:02d}", "action": act,
                                     "repeat": f"r{r:02d}",
                                     "branch": f"d{dp:02d}-a{an:02d}-{act}-r{r:02d}"})
    seed = int(hashlib.sha256(f"{design['master_seed']}:{arm}".encode()).hexdigest()[:12], 16)
    random.Random(seed).shuffle(rows)
    for i, r in enumerate(rows): r["order"] = i
    return rows

def admissible(design, mech, action):
    return action in design["mechanisms"][mech]["actions"]

def outcomes(acks, present, fault_t, horizon, rate):
    """acks: writer records of this branch; present: client_seq values on the
    surviving primary. Times are seconds from writer start."""
    period = 1.0 / rate
    acked = {a["seq"] for a in acks if a.get("ok")}
    lost = sorted(acked - set(present))
    ok_after = sorted(a["t_ack"] for a in acks if a.get("ok") and a["t_ack"] >= fault_t)
    unavailable, prev = 0.0, fault_t
    for t in ok_after + [horizon]:
        gap = t - prev
        if gap > 2 * period:
            unavailable += gap - period
        prev = t
    fails = sorted(a["t"] for a in acks if not a.get("ok") and a["t"] >= fault_t)
    if fails:
        rec = [t for t in ok_after if t > fails[0]]
        rto = (rec[0] - fault_t) if rec else horizon - fault_t
    else:
        rto = 0.0
    return {"acked": len(acked), "acked_lost": len(lost), "unavailable_s": round(unavailable, 3),
            "rto_s": round(rto, 3), "failed_attempts": sum(1 for a in acks if not a.get("ok"))}

def objective(o, horizon, dual_primary_s):
    return o["unavailable_s"] / horizon + 0.5 * (o["acked_lost"] > 0) + 1.0 * (dual_primary_s > 0)

def fingerprint_hash(fp):
    # The timeline is recorded but not compared: the sandbox smoke test showed
    # that Patroni starts the restored former primary in recovery and promotes
    # it, so every restore advances the timeline by a non-deterministic amount
    # (1 -> 3 on the first restore). Leader identity, table content and replica
    # state are compared.
    keep = {k: fp[k] for k in ("leader", "rows", "max_seq", "md5", "replicas_streaming", "lag_bytes")}
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:16]

# ---------------- docker plumbing ----------------
def sh(cmd, check=True, timeout=120, capture=True):
    p = subprocess.run(cmd, cwd=HERE, shell=isinstance(cmd, str), text=True,
                       capture_output=capture, timeout=timeout)
    if check and p.returncode != 0:
        raise RuntimeError(f"{cmd}: {p.stderr.strip()[:400]}")
    return p.stdout.strip() if capture else ""

def dc(args, **kw): return sh(["docker", "compose", "-p", PROJECT] + args, **kw)
def cname(node): return f"{PROJECT}-{node}-1"
def psql(node, q, timeout=5):
    return dc(["exec", "-T", node, "psql", "-U", "postgres", "-At", "-c", q], timeout=timeout)

def members():
    for n in NODES:
        try:
            out = dc(["exec", "-T", n, "/opt/patroni/bin/patronictl", "-c", "/tmp/patroni.yml",
                      "list", "-f", "json"], timeout=10)
            return json.loads(out)
        except Exception:
            continue
    return []

def lag_mb(m):
    try: return int(m.get("Lag in MB", 0) or 0)
    except (TypeError, ValueError): return 10**9   # "unknown" lag is not caught up

def wipe():
    """Remove the containers AND the volumes. `compose down -v` alone leaves
    volumes it did not create (the restore creates them), which the smoke test
    caught: a 'fresh' bootstrap inherited the previous branch's data."""
    dc(["down", "-v", "--remove-orphans"], check=False, timeout=180)
    for v in VOLS: sh(["docker", "volume", "rm", "-f", f"{PROJECT}_{v}"], check=False)
    left = [v for v in VOLS if sh(["docker", "volume", "ls", "-q", "-f", f"name=^{PROJECT}_{v}$"], check=False)]
    if left: raise RuntimeError(f"volumes survived the wipe: {left}")

def leader():
    for m in members():
        if m.get("Role") == "Leader": return m["Member"]
    return None

def wait_healthy(timeout=180, stable=3):
    """One leader, two streaming replicas at zero lag, seen `stable` polls in a
    row. Readiness, not state: the smoke test showed restored replicas spend
    tens of seconds replaying onto the restored leader's new timeline, and a
    fingerprint taken then differs only because it is early."""
    t0, ok = time.time(), 0
    while time.time() - t0 < timeout:
        ms = members()
        good = (ms and sum(m.get("Role") == "Leader" for m in ms) == 1 and
                sum(m.get("State") == "streaming" and lag_mb(m) == 0 for m in ms) == 2)
        ok = ok + 1 if good else 0
        if ok >= stable: return True
        time.sleep(2)
    return False

def wait_sql(node, timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if psql(node, "SELECT pg_is_in_recovery()", timeout=5) == "f": return True
        except Exception:
            pass
        time.sleep(2)
    return False

def fingerprint():
    L = leader()
    if not L or not wait_sql(L): return {"leader": L, "hash": None}
    psql(L, "CHECKPOINT", timeout=30)
    rows, mx, md5 = psql(L, "SELECT count(*), coalesce(max(client_seq),0), "
                         "md5(coalesce(string_agg(client_seq::text, ',' ORDER BY client_seq),'')) "
                         "FROM pilot_writes").split("|")
    tl = int(psql(L, "SELECT timeline_id FROM pg_control_checkpoint()"))
    ms = members()
    lag = sum(lag_mb(m) for m in ms if m.get("Role") != "Leader")
    fp = {"leader": L, "timeline": tl, "rows": int(rows), "max_seq": int(mx), "md5": md5,
          "replicas_streaming": sum(m.get("State") == "streaming" for m in ms),
          "lag_bytes": lag, "lsn": psql(L, "SELECT pg_current_wal_lsn()")}
    fp["hash"] = fingerprint_hash(fp)
    return fp

def bootstrap(rate, warmup_s, seed_seq=1):
    wipe()
    dc(["up", "-d"] + (["--no-build"] if os.environ.get("PGPILOT_NO_BUILD") else ["--build"]), timeout=900)
    if not wait_healthy(): raise RuntimeError("cluster did not become healthy")
    L = leader()
    if not wait_sql(L): raise RuntimeError("leader never accepted writes")
    psql(L, "CREATE TABLE IF NOT EXISTS pilot_writes(id bigserial primary key, "
            "client_seq bigint unique not null, ts timestamptz default now())")
    dc(["exec", "-T", "client", "python3", "/writer.py", "--rate", str(rate), "--seconds",
        str(warmup_s), "--out", "/out/warmup.jsonl", "--start-seq", str(seed_seq)], timeout=warmup_s + 60)
    t0 = time.time()
    while time.time() - t0 < 60:
        if all(lag_mb(m) == 0 for m in members() if m.get("Role") != "Leader"): break
        time.sleep(1)

VOLS = ["pg1", "pg2", "pg3", "etcd"]
def capture_anchor(path):
    fp = fingerprint()
    dc(["stop"], timeout=180)
    mounts = sum([["-v", f"{PROJECT}_{v}:/v/{v}"] for v in VOLS], [])
    d = os.path.dirname(os.path.abspath(path))
    sh(["docker", "run", "--rm"] + mounts + ["-v", f"{d}:/a", ALPINE, "tar", "czf",
        f"/a/{os.path.basename(path)}", "-C", "/v", "."], timeout=600)
    json.dump(fp, open(path + ".json", "w"), indent=1)
    return fp

def restore_anchor(path):
    wipe()
    for v in VOLS:
        sh(["docker", "volume", "create", "--label", f"com.docker.compose.project={PROJECT}",
            "--label", f"com.docker.compose.volume={v}", f"{PROJECT}_{v}"])
    mounts = sum([["-v", f"{PROJECT}_{v}:/v/{v}"] for v in VOLS], [])
    d = os.path.dirname(os.path.abspath(path))
    sh(["docker", "run", "--rm"] + mounts + ["-v", f"{d}:/a:ro", ALPINE, "tar", "xzf",
        f"/a/{os.path.basename(path)}", "-C", "/v"], timeout=600)
    dc(["up", "-d"], timeout=300)
    return wait_healthy(timeout=240)

# ---------------- faults and actions ----------------
def inject(mech, L):
    if mech == "kill":
        dc(["exec", "-T", L, "bash", "-c",
            "kill -9 $(head -1 /var/lib/postgresql/data/pgdata/postmaster.pid)"], check=False)
    elif mech == "partition":
        sh(["docker", "network", "disconnect", f"{PROJECT}_pilot", cname(L)])
    elif mech == "hang":
        sh(["docker", "pause", cname(L)])

def revert(mech, L):
    if mech == "partition":
        sh(["docker", "network", "connect", "--alias", L, f"{PROJECT}_pilot", cname(L)], check=False)
    elif mech == "hang":
        sh(["docker", "unpause", cname(L)], check=False)

def act(action, mech, L):
    """Launch the action WITHOUT waiting for it, so the branch's timeline is the
    same whatever the action does. The smoke test showed `patronictl failover`
    blocking for over a minute while the leader was paused; that blocking is an
    outcome of the action (recorded as action_rc / action_s), not a failure of
    the branch."""
    if action == "WAIT": return None
    if action == "RESTART":
        if mech == "hang": sh(["docker", "unpause", cname(L)], check=False)
        cmd = ["docker", "restart", "-t", "10", cname(L)]
    elif action == "FAILOVER":
        others = [m for m in members() if m["Member"] != L]
        if not others: return None
        cand = min(others, key=lambda m: (lag_mb(m), m["Member"]))["Member"]
        cmd = ["docker", "compose", "-p", PROJECT, "exec", "-T", cand, "/opt/patroni/bin/patronictl",
               "-c", "/tmp/patroni.yml", "failover", "--candidate", cand, "--force"]
    else:
        raise ValueError(action)
    p = subprocess.Popen(cmd, cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.t0 = time.time()
    return p

def finish_action(p, grace=60):
    if p is None: return {"action_rc": "", "action_s": ""}
    try:
        rc = p.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        p.kill(); rc = "timeout"
    return {"action_rc": rc, "action_s": round(time.time() - p.t0, 1)}

class PrimaryMonitor(threading.Thread):
    """Seconds in which two or more nodes report themselves writable."""
    def __init__(self):
        super().__init__(daemon=True); self.stop = False; self.dual = 0; self.samples = 0
    def run(self):
        while not self.stop:
            prim = 0
            for n in NODES:
                try:
                    if psql(n, "SELECT pg_is_in_recovery()", timeout=1) == "f": prim += 1
                except Exception:
                    pass
            self.samples += 1; self.dual += int(prim >= 2); time.sleep(1)

# ---------------- one branch ----------------
def run_branch(b, design, anchors_dir, out_dir):
    H, F = design["horizon_s"], design["fault_at_s"]
    mech = b["mechanism"]; rate = b["rate"]
    assert admissible(design, mech, b["action"])
    anchor = os.path.join(anchors_dir, f"{b['scenario']}-{b['anchor']}.tgz")
    attempts, fp_match, fp, diff = 0, None, None, {}
    while True:
        attempts += 1
        if b["arm"] == "verified":
            if not os.path.exists(anchor):
                bootstrap(rate, design["warmup_s"]); capture_anchor(anchor)
            restore_anchor(anchor)
            want = json.load(open(anchor + ".json"))
            fp = fingerprint(); fp_match = int(fp.get("hash") == want.get("hash"))
            diff = {k: [want.get(k), fp.get(k)] for k in
                    ("leader", "rows", "max_seq", "md5", "replicas_streaming", "lag_bytes")
                    if want.get(k) != fp.get(k)}
            if fp_match or attempts >= 2: break
        else:
            bootstrap(rate, design["warmup_s"])
            fp = fingerprint(); fp_match = None; break
    row = dict(b, attempts=attempts, fp_hash=fp.get("hash"), fp_match=fp_match,
               fp_diff=json.dumps(diff) if b["arm"] == "verified" else "",
               leader_before=fp.get("leader"), timeline_before=fp.get("timeline"))
    if b["arm"] == "verified" and not fp_match:
        row.update(aborted=1, J_obs=""); return row
    L = fp["leader"]
    ack = f"/out/{b['arm']}-{b['branch']}.jsonl"
    seq0 = SEQ_BASE * (1 + b["order"])
    writer = subprocess.Popen(["docker", "compose", "-p", PROJECT, "exec", "-T", "client", "python3",
                               "/writer.py", "--rate", str(rate), "--seconds", str(H), "--out", ack,
                               "--start-seq", str(seq0)], cwd=HERE)
    mon = PrimaryMonitor(); mon.start()
    time.sleep(F); inject(mech, L)
    time.sleep(design["decision_delay_s"]); proc = act(b["action"], mech, L)
    dur = design["mechanisms"][mech]["duration_s"]
    if dur:
        rest = F + dur - (F + design["decision_delay_s"])
        if rest > 0: time.sleep(rest)
        revert(mech, L)
    writer.wait(timeout=H + 120)
    mon.stop = True; mon.join(timeout=10)
    revert(mech, L)
    action_out = finish_action(proc)
    wait_healthy(design["settle_s"])
    L2 = leader()
    present = [int(x) for x in psql(L2, f"SELECT client_seq FROM pilot_writes WHERE client_seq >= {seq0}",
                                    timeout=30).split()] if L2 else []
    acks = [json.loads(l) for l in open(os.path.join(HERE, "out", os.path.basename(ack)))]
    o = outcomes(acks, present, F, H, rate)
    tl2 = int(psql(L2, "SELECT timeline_id FROM pg_control_checkpoint()")) if L2 else None
    row.update(o); row.update(action_out)
    row.update(aborted=0, leader_after=L2, timeline_after=tl2, dual_primary_s=mon.dual,
               J_obs=round(objective(o, H, mon.dual), 6))
    return row

COLUMNS = ["branch", "scenario", "anchor", "action", "repeat", "J_obs", "arm", "mechanism", "rate",
           "order", "attempts", "aborted", "fp_hash", "fp_match", "leader_before", "leader_after",
           "timeline_before", "timeline_after", "acked", "acked_lost", "unavailable_s", "rto_s",
           "failed_attempts", "dual_primary_s", "action_rc", "action_s", "fp_diff", "error"]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--design", default=os.path.join(HERE, "design.json"))
    ap.add_argument("--arm", choices=("verified", "reset"))
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--minutes-per-branch", type=float, default=2.75)
    a = ap.parse_args()
    design = json.load(open(a.design))
    if a.dry_run:
        tot = 0
        for arm in design["arms"]:
            p = plan(design, arm); tot += len(p)
            cells = {(r["scenario"], r["anchor"], r["action"]) for r in p}
            print(f"arm {arm}: {len(p)} branches, {len(cells)} anchor-action cells, "
                  f"{len({(r['scenario'], r['anchor']) for r in p})} anchors, "
                  f"{len({r['scenario'] for r in p})} design points")
        print(f"total {tot} branches; at {a.minutes_per_branch} min each about "
              f"{tot * a.minutes_per_branch / 60:.1f} h (an assumption until the first ten branches are timed)")
        print("first five (verified):", [r["branch"] for r in plan(design, "verified")[:5]])
        return 0
    addrs = sh("ip -o addr 2>/dev/null || true", check=False)
    ok, why = guard_ok(socket.gethostname(), addrs, os.path.exists("/etc/csc-lab-vm"),
                       os.path.isdir("/root/csc-iot/data/raw"))
    if not ok: sys.exit(f"REFUSED by lab guard: {why}")
    if a.check:
        print("lab guard ok;", sh("docker version --format '{{.Server.Version}}'"),
              sh("docker compose version --short")); return 0
    if not design.get("frozen"): sys.exit("REFUSED: design.json is not frozen (set frozen=true in a dated commit first)")
    if not a.arm: sys.exit("--arm is required")
    outd = os.path.join(a.out, a.arm); os.makedirs(outd, exist_ok=True)
    anchors = os.path.join(a.out, "anchors"); os.makedirs(anchors, exist_ok=True)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    jobs = os.path.join(outd, "jobs.csv"); done = set()
    if os.path.exists(jobs):
        done = {r["branch"] for r in csv.DictReader(open(jobs))}
    with open(jobs, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        if not done: w.writeheader()
        for b in plan(design, a.arm):
            if b["branch"] in done: continue
            t0 = time.time()
            try:
                row = run_branch(b, design, anchors, outd)
            except Exception as e:   # documented technical failure, never a result
                row = dict(b, aborted=2, J_obs="", error=f"{type(e).__name__}: {str(e)[:300]}")
            w.writerow(row); fh.flush()
            print(f"{b['order']:>4} {b['branch']:<24} J={row.get('J_obs')} lost={row.get('acked_lost')} "
                  f"unavail={row.get('unavailable_s')} aborted={row.get('aborted')} {time.time()-t0:.0f}s", flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
