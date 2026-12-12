# Proposed protocol: independent PostgreSQL HA recovery validation (DRAFT, not frozen, not started)

Status: **proposal only.** Nothing here has been run. It is frozen only after the Gate 1 host results are in and the author approves it; the freeze is a dated commit of this file plus the analysis script, before the first execution.

Where it runs: **a dedicated VM or lab host, never the production host.** Failover, process kills and `netem` are destructive by design.

## What it tests (and what it does not)

Gate 1 found that the pooled band is a dispersion-scaled gap threshold whose advantage over Welch–Holm and MCB is not demonstrated (similar coverage and out-of-sample winner agreement). Superseded by gate2/GATE2_PILOT_PROTOCOL.md for the pilot stage. The confirmatory stage therefore does **not** re-test "the Q95 band is a good procedure". It tests the three claims that are the paper's actual content:

- **H1 (prevalence).** In an independent recovery system, a non-trivial share of action-level comparisons between recovery alternatives forked from one verified state is unresolved under the declared single-run criterion. Prespecified: report the share with a cluster bootstrap over anchors; no threshold on "non-trivial" is claimed in advance.
- **H2 (predictive validity).** A forced winner chosen from an evaluation group replicates on a disjoint reference group markedly less often in cells the criterion leaves unresolved than in cells it resolves. Primary contrast: agreement(resolved) − agreement(unresolved), cluster bootstrap over anchors. Same contrast for Welch–Holm and MCB, reported side by side.
- **H3 (admissibility).** Comparisons made from *non-identical* start states (deliberately unfrozen replica lag, unflushed WAL, different connection-pool state) disagree with comparisons made from verified-identical states more often than identical-state comparisons disagree with each other. This is the claim Gate 1 could not test on existing data (all 13 split cells were already unresolved).

Not tested: CSC, any controller, any learned predictor.

## System under test

- PostgreSQL 16 primary + 2 streaming replicas, Patroni with etcd (3 members), HAProxy in front; pgbench TPC-B-like workload at three fixed rates.
- Version pins and container digests recorded in a manifest per execution.

## Fault mechanisms (four)

1. Primary process kill (SIGKILL postmaster).
2. Primary network isolation (netem loss 100 % on the primary's interface).
3. I/O latency injection on the primary data volume (dm-delay or cgroup io.latency).
4. Replica apply lag (netem delay on the replication link) before a primary failure.

## Recovery alternatives (four actions per anchor)

A0 wait for Patroni automatic failover; A1 immediate manual switchover to the least-lagged replica; A2 restart the primary in place; A3 fence the primary and promote with `synchronous_commit` raised. All four forked from the same anchor.

## Anchor state and admissibility

Anchor = a quiesced snapshot (filesystem snapshot of all three data directories + etcd state + HAProxy state) taken after a fixed warm-up. Admissibility check per branch: checksums of the data directories' control files, WAL LSN on every node, Patroni leader key, replication slot positions, pgbench client count. Abort rule: any mismatch aborts the branch before the fault. Post-hoc: anchor-hash comparison across repeats, as in the current paper. For H3 a separate, labelled arm deliberately skips one listed component of the freeze.

## Outcomes (measured, not modelled)

- Time to first successful write after fault (RTO proxy).
- Committed transactions lost (compare client-acknowledged commits against the surviving timeline) (RPO).
- Share of client transactions failed or exceeding a 500 ms budget in the horizon.
- Composite J as in the paper, with weights fixed in this file before any run.

## Design and size (estimate; to be replaced by a pilot measurement)

- 4 mechanisms × 3 workload rates × 10 anchors = 120 anchors; 4 actions; 6 repeats per action (3 evaluation + 3 reference, all 20 partitions scored in both directions).
- 120 × 4 × 6 = 2880 executions. At an assumed 2–3 min per execution that is ~100–150 h of wall time; the pilot (one mechanism, 10 anchors, 240 executions) measures the real figure and the dispersion before the main run.
- H2 is decided on anchors, not partitions; 120 anchors give a cluster bootstrap with reasonable width if at least ~20 % of anchors are unresolved — the pilot checks this and the protocol states in advance that if fewer than 15 anchors are unresolved H2 is reported as underpowered, not as confirmed.

## Analysis (frozen script)

`analysis/independent_reference.py` with `--k-eval 3 --k-ref 3`, unchanged from Gate 1 except for the input reader. Procedures: single, mean, gap@q curve, pooled, action, pair, Welch–Holm, MCB. Exclusions only for documented technical failure (abort rule, missing outcome file), defined here, before any comparative result is seen. No seed or run is discarded for its result.

## Decision rule for the paper

- H2 holds and H3 holds: the paper's contribution is the admissibility-checked instrument plus a validated resolvability audit, on two systems.
- H2 holds, H3 does not: the contribution narrows to the resolvability audit; admissibility checking is reported as a guard that did not bind.
- H2 does not hold: the resolvability claim is withdrawn as a predictive statement and reported as descriptive only.
