# Gate 2 — sandbox smoke test (plumbing check, NOT pilot data)

Run 2026-12-12 in a disposable cloud sandbox (Docker 29.9.3, compose 5.7.1), not on a lab VM and not on the production host. Shortened design (`design.smoke.json`, not committed): one rate (20/s), one anchor per mechanism, one repeat, horizon 45 s, fault at 10 s, partition/hang 20 s, warm-up 10 s. Images were built from sandbox-only Dockerfile variants that trust the sandbox's TLS proxy; the committed Dockerfiles are unchanged. **The numbers below are not data and must not be analysed or cited.** They show only that every mechanism × action path runs end to end.

## Defects the smoke test found and fixed before any pilot data exists

1. **Volumes survived a "fresh" bootstrap.** `docker compose down -v` does not remove volumes it did not create, and the restore created them; a bootstrap inherited the previous branch's rows (max sequence 5 000 900 in an anchor that should hold 201). Fixed: `wipe()` removes the four volumes explicitly and refuses to continue if any survives; restored volumes carry compose labels.
2. **The timeline advances on every restore.** Patroni starts the restored former primary in recovery and promotes it, so the timeline moves by a non-deterministic amount (1 → 3, later 8 → 19/21). Fixed: the timeline is recorded but excluded from the compared fingerprint; leader identity, table content (rows, max sequence, MD5) and replica state are compared.
3. **Fingerprints were taken before replicas caught up.** Restored replicas replay onto the new timeline for ~50 s; an early fingerprint showed 0 streaming replicas and 32 MB lag and aborted the branch. Fixed: `wait_healthy()` requires one leader and two streaming replicas at zero lag in three consecutive polls (restores then took 51–54 s and matched their anchors 4/4).
4. **The leader accepted a write before it was writable.** Fixed: `wait_sql()` waits for `pg_is_in_recovery() = f`.
5. **`patronictl failover` blocked > 60 s while the leader was paused**, which crashed the branch. Fixed: actions are launched without waiting; their exit code and duration are recorded (`action_rc`, `action_s`) as outcomes, and the branch timeline is identical across actions.
6. Lag reported as `unknown` crashed an `int()`; any unparseable lag now counts as not caught up.

## Final smoke run (committed runner, verified arm, after all fixes)

8 of 8 branches executed; 0 fingerprint aborts; 0 technical failures; every restore matched its anchor on the first attempt.

| mechanism | action | unavailable s | RTO s | acked | acked lost | dual-primary s | leader before → after |
|---|---|---|---|---|---|---|---|
| kill | WAIT | 0.66 | 0.0 | 900 | 0 | 0 | pg1 → pg1 |
| kill | RESTART | 4.78 | 15.8 | 897 | 0 | 0 | pg1 → pg1 |
| kill | FAILOVER | 5.78 | 9.0 | 896 | 0 | 0 | pg1 → pg2 |
| hang | WAIT | 18.61 | 18.7 | 522 | 0 | 0 | pg1 → pg3 |
| hang | RESTART | 6.82 | 4.8 | 797 | 0 | 0 | pg1 → pg1 |
| hang | FAILOVER | 22.46 | 22.5 | 443 | 0 | 0 | pg1 → pg1 |
| partition | WAIT | 18.01 | 18.1 | 532 | 0 | 0 | pg1 → pg2 |
| partition | FAILOVER | 18.06 | 18.1 | 533 | 0 | 0 | pg1 → pg2 |

An earlier pass of the reset arm (before fixes 5–6) ran 7 of 8 branches; the eighth was the blocked failover that fix 5 addresses.

What this does and does not show: the stack, the fork-and-verify path, all three faults, all three actions and the outcome extraction work. Single executions cannot show dispersion, resolvability or consequences; that is the pilot's job, on the lab VM, with the frozen design.
