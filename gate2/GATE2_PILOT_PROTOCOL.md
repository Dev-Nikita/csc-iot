# Gate 2 — PostgreSQL HA pilot (protocol draft; not frozen; not run on a lab VM)

Status: **draft.** Frozen by a dated commit that sets `"frozen": true` in `pilot/design.json` and records this file's SHA-256, before the first pilot branch. `run_pilot.py` refuses an unfrozen design.

Where: **a dedicated lab VM only** (4 vCPU, 8 GB RAM, Docker 24+ with compose v2, no production data, `/etc/csc-lab-vm` present). `lab_guard.sh` and `run_pilot.py` refuse the production host (compared by hash), its address, a machine without the marker, and any machine holding the analysis data tree.

## Why this pilot, and what it is not

Gate 1 established, on the CSC testbed only, that (i) the declared resolution verdict is associated with out-of-sample winner agreement (0.986 resolved vs 0.515 unresolved, E=2/F=1), (ii) an advantage of the band over Welch–Holm and MCB is not demonstrated, and (iii) held-out regret in unresolved comparisons is small in absolute terms (0.0034 on J). The pilot does **not** re-test the Q95 band. It asks, on independent recovery software:

- **Q1 external validity.** Do unresolved comparisons between recovery alternatives occur in PostgreSQL HA recovery, and is the resolved/unresolved difference in out-of-sample winner agreement present there?
- **Q2 consequences.** When a preference is unstable, does acting on it cost anything operationally — seconds of write unavailability, acknowledged writes lost, a dual-primary interval — or, as on the CSC testbed, little?
- **Q3 value of start-state verification.** Do branches forked from a verified-identical state (arm `verified`) give more reproducible comparisons than branches started from a conventionally reset cluster with the same warm-up (arm `reset`)? How often does the reset arm's start state differ, and does the difference move verdicts?

It is a pilot: its job is to decide whether a confirmatory campaign is worth running and how large it must be, not to confirm anything.

## System

PostgreSQL 16.4 primary + two streaming standbys (asynchronous), Patroni 3.3.2 with one etcd 3.5.15, HAProxy 2.8.10 routing writes to the leader (`/primary` health check). All versions pinned in `pilot/`. Patroni `ttl` 20 s, `loop_wait` 5 s, `retry_timeout` 5 s, `maximum_lag_on_failover` 1 MB, `use_pg_rewind` on — part of the design, frozen.

## Design (pilot/design.json)

| Factor | Levels |
|---|---|
| Fault mechanism | `kill` (SIGKILL postmaster on the leader), `partition` (leader container disconnected from the network for 30 s), `hang` (leader container paused for 30 s) |
| Workload | acknowledged single-row INSERTs through HAProxy at 10/s and 40/s |
| Design points | 3 mechanisms × 2 rates = 6 |
| Anchors | 2 per design point = 12 |
| Recovery actions | `WAIT` (let Patroni act), `RESTART` (restart the leader container), `FAILOVER` (`patronictl failover` to the least-lagged replica), issued 5 s after the fault; `RESTART` is inadmissible under `partition` (the node cannot be reached) |
| Repeats | 6 per action per anchor (supports E=3/F=3, 20 splits) |
| Arms | `verified`, `reset` |
| Horizon | 90 s; fault at 20 s; settle up to 45 s |
| Size | 192 branches per arm, 384 total; about 17–18 h at an assumed 2.75 min/branch (to be replaced by the timing of the first ten branches) |

Execution order is a seeded random permutation per arm (`plan()`), recorded in `order`.

## Anchors and the abort rule

`verified`: an anchor is captured once per (design point, anchor) after bootstrap, schema creation and a 60 s warm-up at the design point's rate, a CHECKPOINT and replica catch-up; the whole cluster (three data directories and etcd) is stopped and archived. Each branch restores the archive into fresh volumes and computes a fingerprint: leader, timeline, row count, max sequence and MD5 of the acknowledged table, number of streaming replicas, replica lag. A branch whose fingerprint hash differs from its anchor's is **aborted before the fault, re-attempted once from the same anchor, and excluded and counted if it differs again.**

`reset`: each branch bootstraps a fresh cluster and runs the same warm-up; its fingerprint is recorded but not enforced. This is the conventional "reset and re-run" practice.

## Outcomes (primary, each analysed separately)

From the writer's acknowledgement log and the surviving primary:

- `unavailable_s`: write unavailability after the fault (gaps between acknowledgements longer than two periods, plus a gap to the horizon);
- `rto_s`: fault to the first acknowledged write after the first failed one;
- `acked_lost`: acknowledged writes absent from the surviving primary;
- `dual_primary_s`: seconds in which two or more nodes reported themselves writable.

Declared composite for the ranking analysis only: `J = unavailable_s/90 + 0.5·1[acked_lost>0] + 1.0·1[dual_primary_s>0]`.

## Analysis (fixed before data)

1. Per arm, `analysis/independent_reference.py <arm>/ --k-eval 3 --k-ref 3 --cluster design-point` and the same with `--cluster anchor`. Reported: coverage and out-of-sample winner agreement for every procedure; forced-winner agreement split by the declared pooled verdict; held-out regret in J and, separately, in each primary outcome.
2. Q2: held-out consequence of acting on an unresolved E-winner instead of the F-winner, in seconds of unavailability and acknowledged writes lost, with cluster-bootstrap intervals.
3. Q3: between-repeat dispersion (pooled Q95 of within-cell |ΔJ|) by arm; out-of-sample agreement by arm at matched coverage; share of `reset` branches whose start fingerprint differs from the modal fingerprint of their cell; aborted/excluded counts in `verified`.
4. No branch or seed is discarded for its result. Exclusions: the abort rule above, and documented technical failure (writer did not start, compose error) logged with its cause.

## Decision after the pilot (rules fixed now)

| Pilot result | Next decision |
|---|---|
| Unresolved comparisons occur and the resolved/unresolved agreement difference appears on PostgreSQL | Design and preregister the confirmatory campaign, sized from the pilot's dispersion and unresolved share |
| `verified` gives materially lower dispersion or higher agreement than `reset`, or `reset` start states differ often | Make start-state verification a stated contribution, with this evidence |
| Welch–Holm / MCB give the same verdicts as the band | Keep the paper as a measurement-methodology study; no procedural claim |
| Unstable preferences have no visible operational consequence | Limit practical-significance claims; say so |
| No unresolved comparisons, or the effect is absent | The resolvability finding is specific to the CSC testbed; narrow the paper's claims |
| Start states cannot be matched (`verified` aborts persist) | Stop; the instrument does not transfer, which is itself reported |

No percentage-point change in editorial risk is promised from any of these outcomes.

## Smoke test (sandbox, not a pilot result)

See `SMOKE_TEST.md`: the stack and runner were exercised once per mechanism × action in a disposable cloud sandbox with a shortened design, to check that the plumbing works. Its numbers are not data and are not analysed.
