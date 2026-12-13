# The randomised-order arm: design and reading criterion, frozen before it runs

Written 2026-11-09, while the campaign is still executing and before this arm
exists. It is specified now precisely so that the criterion cannot be chosen
after the numbers are seen.

## Why it is required rather than deferred

`L-ORDER-001`: the runner executes a cell as scenario, anchor, action, repeat,
with the same block order in every cell of every matrix, so action identity and
execution position are the same column. The paper's central claim C2 is the
share of between-action comparisons an evaluation can resolve, and that share is
a function of the band **and** of the between-action gap. The gap carries the
confound, so C2 carries it.

An arm with the action order randomised inside each cell is the only thing that
bounds it. If the resolvable share is materially the same, the confound is
measured to be small and C2 reads as a claim about action distinguishability. If
it moves, C2 must be restated as a claim about this evaluation executed in this
order --- which is still a result, and a sharper one about benchmark design, but
a different sentence.

## The design

One matrix, mode F, on the campaign's stack, everything copied from
`bdg2-f-s42` except the order:

    name        bdg2-forder-s42
    points      the same twelve, configs/scenarios-bdg.json, hash 064f7ab679849152
    anchors     2, 8, 14, 20, 26, 30
    actions     NO_OP, THROTTLE, REROUTE
    repeats     6
    branches    12 x 6 x 3 x 6 = 1296, about 7.3 hours at 20.4 s
    seeds       master 42, netem 424242 --- unchanged

**The order rule.** Within each (scenario, anchor) cell, the sequence of the
eighteen branches is a permutation of the three actions x six repeats, drawn
from a seed derived exactly as the campaign's other seeds are:

    order_seed(scenario, anchor) = int(sha256(
        f"csc-iot-BDG-order-{scenario}-{anchor}").hexdigest()[:8], 16)

so anyone can regenerate the schedule. The runner records the realised execution
index of every branch in `startup.json` as `exec_index`, which the existing
matrices do not have and which makes the order analysable rather than merely
randomised.

**Balance, not only randomness.** A free permutation can still put one action
mostly early by chance in a small design. The draw is therefore constrained: in
each cell every action must appear at least once in the first six positions,
once in the middle six and once in the last six. The constraint is part of the
rule, not a retry until the data look good, and the generator refuses a cell it
cannot satisfy rather than relaxing it.

## The order effect is identified INSIDE this arm, not by comparing two matrices

This is the main design decision and it was wrong in the first draft of this
file, which made the F-against-`forder` comparison primary.

In `bdg2-f-s42` action identity and execution position are the same column. In
`bdg2-forder-s42` they are **orthogonal by construction**: every action appears
in every third of the sequence, so position varies within action and action
varies within position. The order effect is therefore estimable **within this
one matrix**, from its own `exec_index`, with no second matrix involved.

That matters because a comparison between two matrices run two days apart
cannot separate the order of execution from whatever changed on the host in
between --- a point raised in review and a correct one. The within-arm estimate
does not have that problem: both the early and the late positions of every
action occur inside the same cell, minutes apart, on one stack.

So the analysis is in two parts with different standing:

* **Primary, within `forder`:** the effect of execution position on `J_obs`,
  estimated with action held fixed, and the effect of action with position
  balanced. If the position effect is small relative to the band, the confound
  in the existing matrices is bounded by a measurement taken where it is
  identifiable.
* **Secondary, `forder` against `f`:** does the headline unresolved share move?
  This is a robustness check on the published number and it inherits the
  two-days-apart problem, so it is reported as robustness and never as an
  attribution of the difference to order alone. Everything else is held
  identical --- points, anchors, repeats, actions, horizon, period, emission
  spread, master and netem seed, stack id --- and the stack fingerprint and
  `startup.json` of both arms are reported beside the comparison so that any
  change is visible rather than assumed away.

## Randomization inference must use the mechanism that was actually used

The order is a **constrained** draw: each action appears in each third of the
eighteen positions. A reference distribution that permutes the action label
freely over all eighteen positions is therefore not the distribution the design
induces, and a test built on it is not a randomization test of this experiment.

Two things are kept apart, and the code must not blur them:

* **Design-based randomization inference**, for the sharp null that assignment
  of an action to a position has no effect. This is valid *because* the
  assignment mechanism is known and was executed as specified, and its reference
  set is **the set of assignments the constrained mechanism could have
  produced** --- enumerated or sampled from the same constrained draw, never
  from free permutations.
* **The permutation test of `analysis/paired_comparator.py`**, whose exactness
  rests on exchangeability of the label. Randomisation makes that assumption
  defensible here in a way it is not in the fixed-order matrices, but it does
  not make the test valid for every null one might state --- equal means with
  unequal dispersion remains outside it.

The generator therefore emits the realised assignment **and** the constrained
reference set it was drawn from, and the analysis asserts that every member of
the reference set satisfies the thirds constraint before using it. A test is
added for exactly that: a reference set containing a free permutation is a bug,
not a conservative choice.

## The reading criterion, decided now

The comparison is `bdg2-forder-s42` against `bdg2-f-s42`: same points, same
anchors, same repeats, same stack, same seeds, one difference.

**Primary quantity:** the unresolved share over the 72 cells, each at its own
pooled band, computed by the machinery already frozen in `MODE_COMPARISON.md`
and `analysis/mode_comparison.py`, with the prefix-exclusion policy applied.

* **Confound bounded (C2 stands as written):** the unresolved shares differ by
  no more than **8 percentage points**, and no cell resolved in both arms names a
  different winner.
* **Confound material (C2 is restated):** the shares differ by more than 8
  points, or cells resolved in both arms disagree on the winner. C2 then becomes
  a claim about an evaluation executed in a declared order, the abstract's
  38--55 % range is reported as order-dependent, and the reporting requirement
  --- publish the order, randomise or balance it --- moves from a limitation to a
  result.
* **Inconclusive:** the shares differ by 8 points or less but some cell resolved
  in both arms disagrees. Reported as inconclusive. One arm at one seed cannot
  separate an order effect from ordinary run-to-run movement, and no further arm
  is run to break the tie, because an experiment extended until it agrees is not
  evidence.

Eight points is chosen against an observed unresolved share of 38--55 %: large
enough that ordinary movement between two runs of 1296 branches will not trip
it, small enough that it would catch an effect able to change the paper's
headline range. It is written here before either number exists.

**And it is a robustness criterion, not a proof of equivalence.** An observed
difference of four points does not establish that the true difference is under
eight. So the secondary comparison carries **two verdicts**, decided here:

| check | what it licenses |
|---|---|
| observed difference <= 8 pp | the descriptive robustness criterion is met |
| the uncertainty interval for the difference lies entirely within +/- 8 pp | the stronger statement: equivalence within this design |

The interval is computed on the **paired** differences --- both arms hold the
same 72 cells, so the cells pair by construction --- resampling **design
points**, because cells inside a point share the fault schedule and the workload
stream. If the first check passes and the second is inconclusive, the result is
reported as robustness without claiming statistical equivalence, and **no further
arm is run to settle it**.

The separate criterion "no cell resolved in both arms names a different winner"
stays, as a strict diagnostic. Over 72 cells it is not an error-rate guarantee
and is not described as one.

## What this arm does not do

It does not make the existing matrices design-valid. Their order was fixed and
stays fixed; `L-ORDER-001` remains OPEN for them. This arm **bounds** the size
of what that confound could have done to the headline, on the same points and
the same substrate. That is the strongest thing available without re-running the
whole corpus, and the paper will say so in those words.

It also does not rescue the permutation test. That test is conditional under
`L-ORDER-001` in the existing matrices; in this arm the action label is
randomised within the cell, so there the test rests on the assignment mechanism
rather than on exchangeability --- though not unconditionally, since the
exclusion rule reads state that followed the assignment --- and if the two arms'
test verdicts differ, that difference is itself the measurement of how much the
conditioning cost.

## When it runs

After the current campaign finishes, as its own matrix, under the run lock. Not
before: changing the runner while F, Q, R and part D are executing would split
the campaign across two designs, which is worse than the limitation it fixes.

---

## Amendment 1, 2026-11-17: three readings needed fixing before they could be read

The arm ran: 1296 branches, the schedule applied, `cell_exec_index` recorded.
Three things in the analysis were wrong or missing and are corrected before any
verdict is taken from them.

**The position effect needed a test, not an eyeball.** Part 1 printed a pooled
mean signed rho and left "small" to the reader. Under no position effect the
sign of each cell's rho is arbitrary, so a sign-flip test of the pooled mean is
available with no assumption about the shape of rho at six points, and it is now
computed and printed with its verdict.

**A winner change in an unresolvable cell overturns nothing.** Part 2 counted
cells whose winner moves after detrending, over all 72. A cell the evaluation
cannot resolve has no conclusion for the adjustment to overturn, so the count is
now also reported among the cells that were **resolved at this arm's band** ---
and that is the only line that bears on a result.

**The randomisation test had the defect I had just removed from the
comparator.** Its statistic was the spread across all three action means, which
is driven by whichever action sits far from the other two --- exactly the
"any pair" reading that was wrong beside the band's top-two verdict. The
top-pair statistic is now computed alongside it, using the same pair of actions
re-labelled by the mechanism, and it is the like-for-like number.

**And the cross-arm check needed a way to run.** `bdg2-forder-s42` is mode F, so
`--ablated` refuses it, correctly: nothing was removed. `--variant` compares two
full-protocol arms that differ in `within_cell_order`, refuses one that differs
in nothing, and compares at the arms' own repeat count rather than truncating to
three --- the three-repeat rule exists to stop a ten-against-three reading from
measuring the repeat count, and with six against six there is nothing to
equalise.
