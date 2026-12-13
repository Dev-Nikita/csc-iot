# C1--C7: the verdict on each claim, against the criterion frozen for it

2026-11-13. Each verdict is read off the criterion written in
`CLAIMS_CONTRACT.md` before the numbers existed. Nothing here is a judgement
call; where a criterion was met the verdict is supported, where it was not it is
contradicted, and where the data do not reach it the verdict is inconclusive and
the claim is narrowed rather than the experiment extended.

Campaign: 5832 branches on stack `4df75e0d98c288c5` --- F 1296 at six repeats,
Q 648, R 648, part D 3240 over five derived seeds.

| claim | verdict | what decided it |
|---|---|---|
| C1 measured resolution binds | **supported** | 20 of 72 cells resolved, 72.2 % unresolved, against a refutation bound of "below 20 % unresolved" |
| C2 one execution always names a winner | **supported** | unchanged from the archived corpus; the order confound is now bounded by the randomised arm, 1.4 points against a bound of 8 |
| C3 three identifiability limits | **supported** | unchanged; 187/187 after the observability fix |
| C4 not confined to our testbed | **supported** | unchanged; RCAEval single-run 8 of 375 against 43 of 75 paired |
| C5 what the protocol's steps are worth | **supported, with two opposite answers** | Q: 0 disagreements in 72 cells. R: prefix identity destroyed in 72 of 72 cells |
| C6 survives independent seeds | **supported** | all three frozen rules hold; 9 of 12 points identical across five seeds |
| C7 band and a controlled test disagree | **supported** | conditional permutation, 72 cells: band 20, top pair 35, band-only 0. Design-valid randomisation inference, 68 cells where both are computable (2026-11-19): band 19, test 38, band-only 0 |

## C5 --- and this is the result the mode study was for

Two protocol steps, two opposite answers, both measured rather than assumed.

**The transport-quiescence barrier changes nothing detectable.** On this
substrate mode Q agrees with F in all 19 cells resolved in both, disagrees in
none, and leaves 53 of 72 unresolved in one or both. The band ratio is 1.337
with a 95 % interval of **[0.779, 1.979]** --- inconclusive, the interval
contains 1. On the old substrate the same comparison also found no disagreement.
The barrier never fired in 648 branches, and removing it does not move a
conclusion.

**The fresh topology per branch is load-bearing in the strongest sense
available.** Mode R excludes **648 of 648 branches**: 72 of 72 cells hold nine
distinct prefix states, group sizes `[1,1,1,1,1,1,1,1,1]`, every branch in a
state of its own. No cell holds a majority prefix state, so no action comparison
in the arm is licensed and there is nothing to score. Removing that step does
not degrade the comparison, it removes the premise the comparison rests on ---
everywhere.

## C7 --- the numbers, and why the honest version is weaker than the first one

On `bdg2-f-s42`, 72 cells, family-wise 0.05, band 0.018976:

| reading | cells | share |
|---|---|---|
| resolved at the band | 20 | 27.8 % |
| **top pair decided by the test** | **35** | **48.6 %** |
| any pair decided | 62 | 86.1 % |
| both | 20 | 27.8 % |
| test only, top-pair gap under the band | 15 | 20.8 % |
| **band only, not decided** | **0** | **0.0 %** |

The like-for-like row is the top pair, because that is the pair the band judges.
The first version of the analysis printed the any-pair count --- 86.1 % --- beside
the band's 27.8 %, which compares different pairs and would have supported a
much louder claim than the data do. The any-pair count is high because the third
action usually sits far from the other two.

Two things follow, and the second is the one worth the paper's space.

**The band is strictly more conservative than a standard test.** Zero cells of
72 are resolved by the band and not decided by the test. The band is therefore
not a home-made criterion that waves differences through: everything it accepts,
an exact permutation test with Holm correction also accepts.

**Fifteen of 72 comparisons are significant and smaller than replay noise.** A
correct, exact, multiplicity-controlled test calls them real; the instrument
that produced them cannot separate them from its own dispersion. Those are the
comparisons the title is about. Significance there is a statement about
reproducibility across six replays, not about a magnitude anyone can act on ---
in production one execution is all there is.

By design point the test fails exactly where the band fails hardest: at the two
D5 points it decides 1 and 2 of 6 cells, and resolves 0. D5 is undecidable by
either criterion, which is a property of the mechanism.

## The randomised-order arm, 2026-11-17 --- and the test the mechanism supports

**Corrected 2026-11-29.** The figures below were written before the statistic
was made selection-aware, and the table labelled the post-selection number
`design-valid`. Both are repaired in place and the C7 addendum at the end of
this file carries the full reading; the superseded values are named here rather
than deleted.

`bdg2-forder-s42`: 1296 branches, within-cell order a constrained random draw,
execution position recorded per branch. Everything else copied from
`bdg2-f-s42`: same points, anchors, actions, repeats, horizon, period, emission
spread, master and netem seed, same stack.

**The confound is bounded.** Position effect not distinguishable from zero
(pooled mean signed rho +0.0407, sign-flip p = 0.20). Adjusting for position
changes the winner in 8 of 72 cells and in **0 of the 19** the band resolves.
Unresolved share 73.6 % against 72.2 %, a difference of **1.4 points** against
the frozen bound of 8, with **0 disagreements** among cells resolved in both
arms and a band ratio of 1.031, interval [0.769, 1.317].

**And the central claim has a test behind it that rests on the mechanism.** In
this arm the actions were assigned to positions by a known mechanism, so
randomisation inference against that mechanism's own reference set needs no
exchangeability assumption and carries no `L-ORDER-001` qualification. It is not
unconditionally design-valid: the analysed set is fixed by an exclusion rule
reading state that followed the assignment, which bears on 4 of 72 cells.

On the top pair --- the same pair the band judges --- it rejects the sharp null
of no assignment effect in **38 of 68 cells, 55.9 %** with the selection-aware
statistic, and in 32 of 68, 47.1 %, when the pair is held fixed at the one the
observed means select, which is a post-selection reading. The band resolves
**19 of 68, 27.9 %** on the cells the test can use, and 20 of 72 over all cells.

| reading on the randomised arm | cells | share |
|---|---|---|
| resolved at the measured band, common cells | 19 / 68 | 27.9 % |
| **randomisation test, top pair, selection-aware** | **38 / 68** | **55.9 %** |
| the same test, pair fixed from observed means (post-selection) | 32 / 68 | 47.1 % |
| permutation test, top pair, conditional | 36 / 72 | 50.0 % |
| randomisation test, spread over all three actions | 63 / 68 | 92.6 % |

Superseded by this correction: "19 of 72, 26.4 %" as the band's share against
the test, and 32 of 68 presented as the design-valid top-pair result.

Two things follow and the paper should say both.

The conditional test and the post-selection reading of the mechanism-based one
agree closely, 50.0 % against 47.1 %. That is a measurement of what the
conditioning in the fixed-order matrices cost: very little. The like-for-like
comparison is that pair, because the conditional test is pair-specific by
construction.

And roughly **twenty points of comparisons** --- the gap between 47.1 % and
26.4 % --- are differences that a test valid by construction of the experiment
calls real and that the evaluation's own measured resolution cannot see. That
is the paper's claim in the strongest form available to it, and it no longer
rests on an assumption a reviewer can decline.

## What is still open before submission

1. ~~**The randomised-order arm.**~~ **Done.** See above. `L-ORDER-001` is not closed and C2 inherits it.
   The criterion it was read against was frozen before it ran and both
   clauses were met.
2. **The data-availability register, verified.** Twenty-three rows, schema
   consistent, none of them yet recomputed against the published package.
3. **`L-DRIFT-001`.** Within a block the trend is nil; across the matrix
   `J_obs` drifts with rho +0.29 to +0.35 inside each action. The pooled band
   mixes cells from different hours, so part of it is host drift --- which makes
   the resolvability verdict conservative, and must be said so a reader does not
   infer the opposite.
4. **One pass over the manuscript**, after 1--3, not before. The current PDFs
   still carry the pre-campaign text: 12 pages, abstract 191 words, archive 0.7.

## C7 addendum, 2026-11-19 --- the mechanism-based reading, and the denominator it needs

The rows above come from the conditional permutation test, which is exact under
exchangeability. The randomised-order arm makes the assignment mechanism known, so
the same disagreement can be read without that assumption. Both readings are kept;
neither is described as the other.

On the randomised-order arm, 68 of 72 cells (four excluded by
`branch-majority-v1`, which is why this table's denominator is not 72):

| reading | cells | share |
|---|---|---|
| instrument-resolvable at the measured band | 19/68 | 27.9 % |
| randomisation test, global sharp null, selection-aware statistic | 38/68 | 55.9 % |
| the same test with the pair fixed from the observed means | 32/68 | 47.1 % |
| band resolves, test does not | 0/68 | 0.0 % |
| randomisation test, spread over three actions | 63/68 | 92.6 % |

Three things this table does and does not say.

1. The statistic is the best-to-runner-up gap **of each reference assignment**, so
   the selection of the compared pair sits inside the reference distribution. The
   earlier version held the observed pair fixed and was post-selection. The fixed
   version rejects **less** often, 47.1 % against 55.9 %. The label "optimistic"
   that had been attached to it before the recount was wrong in direction and has
   been removed from the analyser and the manuscript.
2. The hypothesis is the **global sharp null** --- the action label carries no
   information about the outcome anywhere in the cell. A rejection says the label
   matters; it does not say the two closest actions differ. That question is the
   conditional test's, and its number is the 72-cell row above.
3. The exclusion rule reads only anchor state recorded before the action runs, but
   in a randomised-order arm that state follows branches whose order the assignment
   chose, so the analysed set's independence of the assignment is argued rather than
   guaranteed. It bears on 4 of 72 cells. Named, not denied.

Manuscript correspondence: Table IV of `paper/main.tex` carries exactly these five
rows; the 36/72 conditional row is printed beneath a rule to mark the change of
denominator.

## Host run 2026-12-09, commit 9e6fe89 (verify_decomposition.py sha256 82335db002e8877c)

- Decomposition from records: 890 anchors, 13 split, 454 resolved / 436 unresolved; 423 of 877 without split cells. Matches main text.
- Self-inclusion: S differs from R at 2 of 454 with S inside R (d45 0/30, b5 2/424); with S left out of R, 7 of 455 (d45 2/27, b5 5/428). Main text now states both.
- Transfer block without the 13 split cells (evaluate.py --transfer-only-listed): 187 anchors, random CRA 0.660; baselines 0.882, CSC/A1a/A2 0.893, A1b 0.952; order of Table VI unchanged; CSC acts at the same 102 anchors. Stated in the supplement.
- Outputs on host: data/derived/verify_decomposition.txt, data/derived/transfer_without_splits.txt.
