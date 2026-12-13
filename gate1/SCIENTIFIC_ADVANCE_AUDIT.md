# Scientific Advance Audit — Gate 1 (2026-12-12)

Manuscript: *Comparisons Below the Noise: Resolvability Limits in the Evaluation of Automated Recovery and Diagnosis*. No primary testbed execution was run for this gate, CSC was not changed, no historical criterion or threshold was changed. Nothing was pushed, published or submitted.

## 0. Data actually available for out-of-sample winner agreement

| Matrix | Status | Repeats per action | Usable split |
|---|---|---|---|
| `b5-matrix-v2`, `d45-matrix-v1` (reported) | reported corpus, on the host only | 3 | E=1/F=2 or E=2/F=1 — **host run pending** |
| `b5-matrix-v1` | J_obs valid; superseded only as a design basis for B5 (severity/workload aliasing); one mechanism (D1); 192 anchors | 5 | E=2/F=3, 10 partitions per cell |
| `m2prime-903` | valid for replay dispersion and resolvability; one scenario; 30 anchors | 10 | E=3/F=3 from the first six, 20 partitions per cell |
| `m2prime-901`, `m2prime-902` | **J_obs superseded, must not be reported** (protocol 0.7 entry) | 10 | not used |

So the only six-repeat records are `m2prime-903` (one scenario) and, with five repeats, `b5-matrix-v1`. Both are historical; neither is the reported corpus. Every number below from them is labelled as such.

## 1. Residual defects — closed

| Defect | Resolution | Where |
|---|---|---|
| Continuous Y vs binary failure in the CRC loss | Loss now uses F = 1[Y > θ]; Y stays the continuous share in J_obs; matches `crc.py` `failed()` and `jobs.py` | main Eq. (7) |
| Finite-grid CRC rule | Lemma added: symmetric oracle over the (n+1)-run grid; needs monotone [0,1] run losses, exchangeable runs, n ≥ 9 at δ=0.10; −∞ always feasible; standard CRC argument, no new theory | Supp. S3-E; main points to it |
| CRC is not conditional on acting | Stated in main and supplement | main §IV, Supp. S3-E |
| "No result rests on non-matching prefixes" | Replaced: no ordering changes, no reported rate moves > 0.008 except CSC transfer abstention 0.490 → 0.455 (CSC abstained at all 13 split anchors) | main §V-A; `STRICT_PREFIX_SENSITIVITY.csv` |
| Action dispersion on strict-prefix d45 | 561 pairs per action; Q95 0.01943/0.01942/0.01731; ratio 1.123; pooled/action/pair resolve 30/26/26 of 187 (disagree at 4) | Supp. Table S10, strict rows |
| RCAEval A/B/C and the mean-vs-single-run sentence | The band is applied only to single-run contrasts (A); B and C use mean / suite scales | Supp. S11 |
| Reciprocal rank called continuous | Now "graded"; lattice 1, 1/2, 1/3 … stated; at band 0.750 a single-run contrast resolves only rank 1 vs rank ≥ 5 | main, Supp. S11 |
| Q95 of Bernoulli differences "saturates once any repeat disagrees" | Corrected: it is 1 once more than about 5 % of repeat pairs disagree | main, Supp. S11 |
| Absence of effect / seed / predictor impossibility / degeneracy | Narrowed (no detectable effect, not equivalence; "on these design points"; "none of our predictors"; "no headroom … CSC is worse") | main, supp. |
| "No supported comparison" | Abstract and §V-C now say "unresolved" under the declared criterion | main |
| Transfer regret, PFR, WIR, abstention under strict prefix | Regret 0.0047→0.0051 (CSC), 0.0009→0.0010 (A1b), 0.0055→0.0059 (A2); WIR unchanged; PFR undefined on the block; ordering unchanged; fallback failure rate not printed — TODO | `STRICT_PREFIX_SENSITIVITY.csv` |

Build after the fixes: main 13 pp., supplement 12 pp., abstract 194 words, no undefined references, no overfull boxes; citation check 31/31 with all rows verified.

## 2. Out-of-sample winner agreement (historical matrices)

Script: `analysis/independent_reference.py`. Verdicts are formed on an evaluation group E; they are scored on a disjoint reference group F; all bands are recomputed on E only; rates are averaged per cell and intervals are cluster-bootstrap over cells (partitions of one cell are never treated as independent). The repeat mean is not used as ground truth.

**b5-matrix-v1, E=2 / F=3, 192 cells, 1920 cell-partitions** (`gate1/local/*b5v1-e2r3.csv`):

| Procedure | Coverage | Agreement with F (95 % CI) | Regret on F | Contradicted on F |
|---|---|---|---|---|
| single (one execution, forced) | 1.000 | 0.874 [0.84, 0.91] | 0.0006 | 0.000 (band) / 0.001 (test) |
| mean of E (forced) | 1.000 | 0.877 [0.83, 0.91] | 0.0006 | 0.000 / 0.001 |
| pooled band (historical) | 0.767 | 0.998 [≈1.00] | 0.0000 | 0 |
| action-specific band | 0.765 | 0.999 | 0.0000 | 0 |
| pair-specific band | 0.766 | 0.998 | 0.0000 | 0 |
| Welch, Holm | 0.716 | 0.998 | 0.0000 | 0 |
| MCB (Bonferroni approx.) | 0.773 | 0.993 [0.99, 1.00] | 0.0000 | 0 |
| observed gap, top 80 % | 0.797 | 0.982 [0.97, 0.99] | 0.0001 | 0 |
| observed gap, top 70 % | 0.698 | 1.000 | 0.0000 | 0 |

Forced winner, split by the historical pooled verdict on E: **resolved 0.998, unresolved 0.478 [0.38, 0.58]** (single execution: 0.998 vs 0.469 [0.38, 0.55]); regret in unresolved cells 0.0026, about one seventh of the matrix band (0.019).

**m2prime-903, E=3 / F=3, 30 cells, 600 cell-partitions:** pooled 0.905 coverage / 0.994 agreement; MCB 0.902 / 1.000; Welch 0.885 / 1.000; forced single 0.963. Unresolved cells: 57 cell-partitions (about three cells), forced-mean agreement 0.632 with CI [0.14, 1.00] — **underpowered, not evidence either way.**

Stratification: `b5-matrix-v1` has one mechanism (D1), so mechanism strata are degenerate. By the observed E gap, forced winners agree 1.000 in the middle and top terciles and 0.63 in the bottom tercile; the pooled band covers 30 % of the bottom tercile at 0.984 agreement.

## 2b. Reported corpus (host run, commit 0e680af)

`b5-matrix-v2` + `d45-matrix-v1`, 890 anchors. Three repeats allow only |E|=2/|F|=1 (bands formed on E) or |E|=1/|F|=2 (no band can be formed on a single execution, so only the forced and gap rules apply — the `pooled 0.000 coverage` line of that run is this structural limit, not a result).

| Procedure (E=2, F=1) | Coverage | Agreement [95 % CI] |
|---|---|---|
| one execution, forced | 1.000 | 0.747 [0.72, 0.77] |
| E mean, forced | 1.000 | 0.758 [0.73, 0.78] |
| pooled band | 0.518 | 0.986 [0.98, 0.99] |
| action band | 0.515 | 0.986 |
| pair band | 0.514 | 0.988 |
| Welch, Holm | 0.467 | 0.985 |
| MCB | 0.541 | 0.976 [0.97, 0.98] |
| gap, top 50 % per matrix | 0.500 | 0.949 [0.94, 0.96] |

Forced E-mean winner (design-point bootstrap, 155 clusters, stratified by matrix; commit ed69f45): **resolved 0.986 [0.979, 0.991], unresolved 0.515 [0.477, 0.554]**; one execution 0.986 vs 0.491 [0.456, 0.529]; held-out regret 0.0002 [0.0001, 0.0003] vs 0.0034 [0.0028, 0.0041]. Strict prefix (877 anchors): 0.986 vs 0.521 [0.482, 0.559]. Anchor-level intervals are slightly narrower (unresolved 0.515 [0.481, 0.550]). Zero-variance units 40 of 2670; conservative variants welch_c / mcb_c: coverage 0.454 / 0.527, agreement 0.984 / 0.976. Ties: 0 for the E mean, 3 for single executions.

Correction recorded: before ed69f45 the pooled "ALL" rows keyed anchors and design points by the group label, so b5 and d45 cells sharing scenario/anchor ids were merged into one cluster and the matrix strata collapsed. Point estimates were unaffected; the intervals above replace the earlier ones. E=1/F=2: forced agreement 0.758; d45 strict prefix 0.620 [0.57, 0.68]. With |F|=1 the "contradicted (band)" column is degenerate (no band on one observation) and is not interpreted.

The historical-matrix finding is reproduced on the reported corpus. The pooled band beats a fixed-quantile gap rule at matched coverage (0.986 vs 0.949) because it scales the threshold to each matrix's dispersion; Welch–Holm and MCB do the same and match it.

## 3. Strong baselines — what they show

Same data, same E, same budget for all procedures (`EVALUATION_BASELINES.csv`).

1. The pooled band **is** an observed-gap threshold whose level is set by repeat dispersion; it lies on the gap-threshold curve by construction.
2. At similar coverage its out-of-sample winner agreement is similar to that of Welch–Holm and of MCB (0.99–1.00 at 0.72–0.77 coverage). **An advantage of the band over these standard procedures is not demonstrated.** This is not a test of equivalence, and with two or three executions per action the variance estimates have few degrees of freedom.
3. Forced winners are almost never *contradicted* on F; in unresolved cells they are often *not reproduced* (agreement 0.47–0.52 against 0.333 for a uniform choice among three actions; no chance model for near-tied pairs is claimed). The failure mode of a single execution is an unsupported preference, not a confidently wrong one, and its cost in regret is small.

Separation of questions: (a) expected advantage — Welch/MCB on E; (b) single-execution repeatability — the pooled band; (c) practical importance — regret on F. On these data (a) and (b) select the same cells; (c) shows unresolved cells are low-stakes.

## 4. The actual scientific advance

| Question | Answer from existing records |
|---|---|
| Does the pooled band carry information beyond the observed gap? | **No.** It is a gap threshold; its only content is a dispersion-derived scale. |
| Does it improve out-of-sample agreement over conventional methods? | **Not demonstrated.** Similar at similar coverage (historical matrices and reported corpus); no equivalence test. |
| Is state-admissibility checking the dominant contribution? | **Not demonstrable here:** all 13 split cells were already unresolved; excluding them changes no ordering. |
| Is the apparent benefit only conservative abstention? | **Yes, for the procedure.** Any of the procedures buys the same agreement by abstaining on the same cells. |
| Are the data sufficient? | Partly. Six-repeat data exist only for one scenario; the reported corpus allows only E=1/F=2 or E=2/F=1 (host run pending). |

What remains defensible: (i) the instrument — every recovery action forked from one state verified equivalent in its recorded projection, with abort and post-hoc guards; (ii) the measurement — about half of the action comparisons in this recovery benchmark are unresolved, and (new, historical data) out-of-sample winner agreement there is 0.47–0.52 (uniform choice 0.333) against ≈0.99 where resolved, at small absolute held-out regret; (iii) robustness — Welch–Holm and MCB reach similar coverage and agreement, so the finding does not hinge on the band. The paper should present the band as a declared resolution rule and state that its advantage over standard procedures is not demonstrated; it should **not** present it as a new inferential method.

## 5. Prior art

See `NOVELTY_MATRIX.md`. Closest: rigorous benchmarking (Kalibera & Jones; Georges et al.), ranking and selection / indifference zone (Bechhofer; Kim & Nelson), MCB (Hsu), DBench, PILOT. New references there are unverified and carry no DOI.

## 6. Next stage

The existing records support a narrower, defensible contribution (Section 4). The PostgreSQL stage (`PROPOSED_POSTGRESQL_PROTOCOL.md`) is designed to test that contribution — prevalence (H1), predictive validity of resolved vs unresolved (H2), and whether admissibility checking changes verdicts (H3) — not to repeat the Q95 analysis. It is a proposal; it is not frozen and must not run on the production host.

## 7. Verdicts

| Dimension | Verdict | Why |
|---|---|---|
| Mathematical validity | **GO** | CRC finite-grid lemma written, F/Y separated, Bernoulli and RR statements corrected |
| Experimental validity | **GO** | strict-prefix sensitivity measured; independent-reference result reproduced on the reported corpus |
| Additional methodological value | **HOLD** | the band is not better than Welch–Holm / MCB; the advance is the instrument and the measurement, not the rule |
| External validation | **HOLD** | no independent recovery system; RCAEval is diagnosis, not recovery |
| Submission readiness | **Conditional GO** | claims now positioned as in Section 4 in main and supplement; blocked only by a new archive release containing `analysis/independent_reference.py` (author approval needed); the risk of an "insufficient advance" desk reject remains |

Scripts running is not the basis of any verdict above.
