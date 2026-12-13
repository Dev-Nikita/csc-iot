# NOVELTY_DECISION.md — what remains after subtracting the known

Written 2026-11-19, before submission to IEEE TDSC. `NOVELTY_AUDIT.md` (2026-08-25)
audited the novelty of *CSC as a control method* and is retained as the record of
that round. It does not audit the paper's current contribution, which is the
evaluation methodology; CSC is one candidate inside it. This file does that, and
it is written the only way such a file is worth writing: by subtracting
everything the literature already establishes and stating what is left, in a form
a reviewer can falsify.

## 1. What is NOT new, and is cited as not new

| already established | by | what the paper must therefore not claim |
|---|---|---|
| dependability measurements carry uncertainty; results from different experimental techniques may not be comparable | Skarin, Barbosa, Karlsson, EDCC 2010 | that measuring uncertainty in dependability testing is itself the contribution |
| faultload representativeness and the validity of what fault injection measures | Natella, Cotroneo, Madeira, CSUR 2016 | that validity of a dependability experiment is a new concern |
| deterministic replay of distributed executions, and minimising them | Scott et al. (DEMi), NSDI 2016 | that replaying a distributed execution is new |
| counterfactual estimation from traces under a causal model | Alomar et al. (CausalSim), NSDI 2023 | that counterfactual evaluation of unselected alternatives is new |
| executing recovery in situ against production state to preview it | Li, Cai, Lou (PILOT), NSDI 2026 | that executing a candidate recovery action rather than predicting it is new |
| controlled perturbation of a running system as a discipline | Basiri et al., IEEE Software 2016; Malik et al. (CHESS), SEAMS 2023 | that perturbing a live system under a protocol is new |
| repeated runs change what a benchmark comparison supports; no dominant RCA method; synthetic performance does not predict real | Pham, Ha, Zhang, ASE 2024; RCAEval | that "repetitions matter" is a finding of ours |
| permutation, randomisation and equivalence testing; Holm; conformal risk control | standard statistics; Angelopoulos et al. | that any test used here is new machinery |

Everything in that column is in Related Work with the citation attached. A
reviewer who reads only Section II should come away knowing we claim none of it.

## 2. What is left after the subtraction

Three things survive, and only the first two are strong.

**N1. A comparison's admissibility is a checked precondition that can fail, decided
from pre-action recorded state and frozen before any outcome is read.**
Prior replay work replays in order to *obtain* an outcome. None of it publishes,
per comparison, a licence that the compared executions began from the same
future-relevant state, nor a policy for what to do when the licence fails that was
fixed before the comparative results were seen. Here: prefix identity is verified
per cell, the exclusion policy is `branch-majority-v1`, frozen by the runner before
the gate that consumes it; it holds in every cell of two matrices and fails in 13 of
200 of a third. Without a fresh topology per branch, 648 of 648 branches are
unlicensed and every cell reconstructs nine distinct prefix states — the comparison
is not degraded, it is inadmissible. **Falsifiable by:** exhibiting prior work in
dependability or systems evaluation that reports a per-comparison admissibility
verdict, derived from recorded state, under a pre-registered exclusion policy.

**N2. Three different verdicts about the same comparison, kept apart and measured
on one denominator.** (i) Is the comparison licensed at all (N1). (ii) Does a test
reject, and which null — the global sharp null under the known assignment
mechanism, or the pair-specific one under exchangeability. (iii) Can the
instrument resolve the difference, at a dispersion measured from repeated
identical executions. On the 68 cells where all three are computable: band 19/68
(27.9 %), randomisation test against the assignment mechanism 38/68 (55.9 %), cells the band resolves
that the test does not 0/68. The literature in row 1 of §1 reports (ii), and
sometimes (iii) as run-to-run variance; it does not separate (i) from (iii), and the
wedge between (ii) and (iii) is not quantified anywhere we found.
**Falsifiable by:** prior work reporting those three verdicts separately on a
common set of comparisons.

**N3. The protocol's own steps are ablated and priced.** An evaluation methodology
is ablated rather than a system: quiescence barrier removed (no detectable change;
band ratio 1.031, interval [0.769, 1.317] — inconclusive, no equivalence margin
declared), fresh topology removed (premise destroyed, see N1), five independent
seeds (9 of 12 points identical), execution order randomised under a constraint
(position effect indistinguishable from zero, 0 winner changes, 1.4 points against
a bound of 8). This is a weaker kind of novelty — it is good practice, not a new
idea — and is claimed as evidence for N1 and N2, not on its own.

## 3. The transfer that must be labelled as a transfer

The three identifiability limits are the same *kind* of statement Boolean network
tomography makes for topology (Bartolini et al., ToN 2020), applied to the state a
controller reads. The paper says so. The novelty is the instance and the
instrumentation requirement attached to each limit, not the notion of
unidentifiability.

## 4. What this is not

Not a theorem. There is no new general bound on distinguishability, and the paper
states none. The advance is experimental-methodological: a protocol, a licence
condition, a measured resolution, and an audit saying which comparisons each
licenses. TDSC publishes work of that class; whether an editor judges this
instance significant enough is not something this document can settle, and no
probability is invented here.

Not a demonstration that the band is superior to statistical testing. The
quantitative relation on these cells is that the band is the *more conservative*
instrument, which is a property of this apparatus on these 68 cells, not a general
ordering of methods. Any sentence implying the band "beats" a test is wrong and is
not in the manuscript.

Not externally replicated as a whole. RCAEval validates one component — that
repetitions change what a comparison supports — on an independent benchmark, with
a different task and a weaker dispersion instrument. It is not an independent
reimplementation of the protocol.

## 5. Decision

**GO for IEEE TDSC**, conditional on three gates, each verifiable and none of them
a new experiment:

1. `analysis/order_within_arm.py` recomputed on the archived campaign data by a run
   that is not reading expected values from the manuscript, reproducing 19/68,
   38/68, 32/68 and 0/68, with the constrained reference set and the exclusion
   count printed.
2. The manuscript's three-verdict framing (N2) present in the abstract and the
   introduction, not only in Section VI — it is the contribution a reviewer must be
   able to state after one page.
3. `data_availability.csv --package` run against the published archive with every
   level-A row PASS, and the Zenodo DOI in the text resolving to that archive.

**NO-GO** condition, stated in advance: if a reader who has §1 in hand cannot name
a result in §2 that §1 does not already contain, the paper is a careful application
of known methods on one testbed, and it should go to a venue that values that
(DSN, ISSRE) rather than be padded to look like more.
