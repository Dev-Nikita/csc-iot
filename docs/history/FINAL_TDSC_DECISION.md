# FINAL_TDSC_DECISION.md

2026-11-19. Written against the files verified in place, not against a report of
changes. Authoritative pair at the time of writing:

| file | pages | checked for |
|---|---|---|
| `paper/main.pdf` | 13 | 38/68, 55.9 %, Skarin [15], Natella [16], Table IV five rows |
| `paper/supplement.pdf` | 10 | §S13 |

Stale copies that existed in `paper/submission-ready/` (12-page main, 9-page
supplement, 9 November) have been replaced; `VERSION.txt` there now records both
SHA-256 values, and `main-camera-ready.pdf` was renamed `…STALE-20261109.pdf`.
Four superseded drafts under `Claude outputs/` were moved to
`_superseded-20261119/`. Every number below was read from the current build or
from the repository, not from a previous summary.

---

## 1. Established scientific contribution

Three results survive subtraction of the nearest literature. The subtraction
itself is in `NOVELTY_DECISION.md`; this section states only what is left and
where its evidence is.

**C-A. A comparison's admissibility is a checked precondition that can fail,
decided from pre-action recorded state under a policy frozen before any outcome
is read.** Evidence: prefix identity verified per replay cell, holding in every
cell of `b5-matrix-v2` and the cost pilot and failing in 13 of 200 cells of
`d45-matrix-v1` (§V-A); policy `branch-majority-v1` in `PREFIX_EXCLUSION.md`,
frozen by the runner before the gate that consumes it; with the per-branch fresh
topology ablated, every one of 72 cells reconstructs nine distinct prefix states
and 648 of 648 branches are unlicensed (§VI-D). Weaker reading the data allow:
this establishes that *this* protocol's comparability premise can be destroyed by
removing *this* step; it does not establish that this particular state-restoration
mechanism is universally necessary. The manuscript states the weaker reading.

**C-B. Three verdicts about one comparison, separated and measured on one
denominator.** Admissibility (C-A); statistical detectability, with the null
named; instrument resolution at a dispersion measured from repeated identical
executions. On the 68 cells where all three are computable: band 19/68 (27.9 %),
randomisation test against the assignment mechanism 38/68 (55.9 %), the same test with the pair fixed
from observed means 32/68 (47.1 %), cells the band resolves that the test does
not 0/68. The conditional permutation reading, 36/72, is printed beneath a rule
because its denominator differs. Weaker reading: the band is, on these cells, the
more conservative instrument. That is a property of this apparatus on these
cells, not an ordering of methods, and no sentence in the manuscript claims
otherwise.

**C-C. The protocol's own steps are ablated and priced.** Quiescence barrier
removed: no detectable change, 0 disagreements in the 19 cells resolved in both,
band ratio 1.031 with interval [0.769, 1.317] — inconclusive, no equivalence
margin declared. Fresh topology removed: see C-A. Five independently derived
seeds: 9 of 12 points identical. Execution order randomised under a constraint
fixed in advance: pooled ρ = +0.041, sign-flip p = 0.20, 0 winner changes among
band-resolved cells, unresolved share moves 1.4 points against a bound of 8.
This is good practice rather than a new idea, and is claimed as support for C-A
and C-B, not on its own.

**What is explicitly not claimed as new**, with citations in Related Work:
uncertainty in dependability measurement and incomparability across
fault-injection techniques (Skarin, EDCC 2010); faultload representativeness
(Natella, CSUR 2016); deterministic replay of distributed executions (DEMi, NSDI
2016); counterfactual estimation from traces (CausalSim, NSDI 2023); in-situ
execution of recovery (PILOT, NSDI 2026); controlled perturbation of a live
system (Basiri 2016; CHESS, SEAMS 2023); that repetitions change what a
comparison supports (Pham, ASE 2024; RCAEval); permutation, randomisation,
Holm, conformal risk control.

**Not a theorem.** There is no new general bound on distinguishability and the
paper states none. The advance is a protocol, a licence condition, a measured
resolution and an audit of which comparisons each licenses.

---

## 2. Critical blockers

Only proven items. Each names the artifact it was found in.

**B1 — the cover letter actually on disk was the wrong paper. FIXED.**
`paper/submission-ready/cover_letter.docx` and the identical copy in
`submission-ready-keep/` (both sha256 `ff396ba54f4b…`) were the 9 November
letter. Extracted from `word/document.xml`: title *"What Telemetry Must Expose
to Verify Self-Healing Decisions: Three Identifiability Limits for Mobile Edge
Services"*; four authors, including Oksentyuk and Oborska; archive
`10.5281/zenodo.23321904`, version 0.3. The `cover_letter.md` beside it is
current and correct (right title, two authors, `zenodo.23835333` v0.7). The
`.docx` had never been regenerated after the `.md` was rewritten, and the `.docx`
is the file that gets uploaded. Regenerated from the `.md`; the new file
contains the correct title, two authors and the correct DOI, and contains neither
the old title nor the two additional names.
**Residual decision, not mine:** if four authors are in fact intended, then the
manuscript, the author-contributions statement, the AI-use declaration and the
portal metadata must all change together. This file does not settle authorship;
it only makes the letter agree with the manuscript as the manuscript now stands.

**B2 — η_J was defined without stating what it does not control. FIXED.**
§IV-C defined η_J = Q_0.95(|J_{r_i}(a) − J_{r_j}(a)|) and the decision rule, and
said η_J is a property of one runtime stack, but said nothing about its
inferential status. The review's objection is correct in form: the 95th
percentile of within-action pairwise differences is not a 95 % error bound on a
difference of *means*. The defensible statement, now in the text: |ΔJ| between
two single executions of the same action is exactly the contrast a single-vs-single
comparison would show under the sharp null of no action effect, so η_J fixes the
rate at which a same-action pair is called different — pooled across cells and
unadjusted for multiplicity — and controls nothing about a contrast of means over
repeats, which concentrates faster, nor about operational relevance. The term
"confidence" is not used of η_J anywhere in the manuscript.

**B3 — the exclusion rule's independence from the assignment. FIXED earlier
today.** In a randomised-order arm the anchor state the rule reads follows
branches whose order the assignment chose, so independence of the analysed set
from the assignment is argued rather than guaranteed; it bears on 4 of 72 cells.
Now stated in §VI-D, printed by `analysis/order_within_arm.py`, and recorded in
`EVIDENCE_AUDIT.md` C7, whose summary row had carried only the 72-cell
conditional reading.

**B4 — the central statistic has not been recomputed independently. OPEN, and
not closable from this environment.** The campaign data are on the analysis host,
not in the repository, so nothing here can verify 38/68 against the data; what
has been verified is that the manuscript, the analyser's printed reading and
`EVIDENCE_AUDIT.md` now agree with each other on all five rows and on both
denominators. Closing condition: a run of
`python3 -I analysis/order_within_arm.py --matrix bdg2-order-s42` on the archived
stack reproducing 19/68, 38/68, 32/68, 0/68 and 63/68, with the constrained
reference set and the exclusion count printed, by a run that is not reading
expected values from the manuscript.

**B5 — reproducibility register not run against the published package. CLOSED
2026-11-29; see §7 for what it found.**
`--schema-only` passes: 23 rows, 19 level A, 3 level B, 1 level C, schema
consistent, and the three central level-B rows (`rcaeval_hit1_flip`,
`rcaeval_replication`, `accounting_audit`) are exactly the ones the data-availability
statement names explicitly. The full `--package` run needs the built Zenodo
directory, and the DOI in the text must resolve to that archive.

**Not blockers, contrary to the external review.** (i) `32/68 = 47.1 %` in
Table IV is a deliberate sub-row — the same test with the pair fixed from the
observed means, printed to show the cost of post-selection — not residue of an
older analysis. (ii) There is no figure 26.4 % in the manuscript; the band's
share is 27.9 %. (iii) The 12-page main and 9-page supplement the review audited
were the `submission-ready/` copies, now replaced.

---

## 3. Minimal corrections made in this pass

| change | place | verification |
|---|---|---|
| η_J's inferential status stated: declared resolution rule, single-vs-single contrast under the sharp null, not a bound on a contrast of means, not operational relevance | §IV-C | present in the PDF; the word "confidence" still absent for η_J |
| the three questions named before the contribution list, so a reader has the framing on page 1 | §I | present in the PDF ahead of the enumerate |
| exclusion independence in the randomised arm, 4 of 72 cells | §VI-D | present in the PDF |
| audit-trail and duplicated prose compressed to pay for the three additions | §I, §IV–§VII | 13 pages; abstract 198 words in source and 198 rendered; no undefined reference or citation |

**Deliberately not done: collapsing the five contributions into three.** The
external review is right that admissibility should be read first, and that is now
delivered by the framing sentence and by the abstract, which already carries the
licence ("removing the fresh topology leaves no comparison licensed at all"), the
test-against-band comparison on common cells, and "the band accepts nothing the
test rejects". Renumbering the list additionally moves a cross-reference ("the
method used to demonstrate the third contribution is CSC") and the mapping from
each bullet to its evidence section, for a presentational gain the framing
sentence already obtains. It is available on request and is an author's decision,
not a correctness one.

---

## 4. GO / NO-GO

**GO for IEEE TDSC, conditional on B4 and B5.** No open item concerns the
correctness of a reported number or the agreement of the manuscript with the
analysers. B1 and B2 were real and are closed. The claim is not that nothing
further could be said about the manuscript --- an earlier version of this
paragraph read that way and was too absolute. Three qualifications were
tightened after it was written, and are recorded in §3 as B6; wording can always
be tightened again, and that is not a reason to reopen §2. B3 is closed.

**The live risk is not technical.** It is the editorial judgement the external
review phrases accurately: whether the methodological advance beyond established
dependability benchmarking and statistical inference is demonstrated. That
judgement is answered, if it is answered at all, by one paragraph — C-A plus C-B
above — and `NOVELTY_DECISION.md` §2 is written to be that paragraph. No
probability of desk reject is assigned here, because none can be computed.

**Stop condition, declared now so that it binds later.** Once B4 returns the five
figures and B5 passes, the files are frozen and the paper is submitted. A further
stylistic observation is not grounds to reopen an item already closed in §2, and
no new experiment is to be started without a hypothesis that an existing dataset
cannot answer.

---

## 5. Second pass, 2026-11-20 — B6: three qualifications tightened

None of these changed a number. Each narrowed a statement to what the design
actually supports, after an external reading objected that the wording ran ahead
of the evidence. All three objections were correct.

**B6-a. "design-valid" was unconditional and the exclusions are not.** If the
analysed set depends on the realised assignment, unconditional validity does not
follow from knowing the mechanism alone — and §VI-D itself discloses that the
exclusion rule reads state that follows assignment-ordered branches. The term is
removed from the manuscript and the supplement. §VI-D now says that inference
against the mechanism's own reference set "replaces the exchangeability
assumption with the assignment and exclusion conditions stated here", the
subsection heading reads "A randomisation test rejects where this evaluation
cannot resolve", and the later sentence reads "a test resting on the assignment
mechanism rather than on exchangeability". The supplement's "close to the
design-valid 32 of 68" now reads "obtained under the assignment mechanism".
`grep -c design-valid` over both sources returns 0.

**B6-b. η_J's rate is empirical and its pairs are dependent.** §IV-C now states
that η_J fixes the same-action false-call rate "empirically and on the pooled
calibration sample", that the pairwise differences entering it share repeats and
are therefore dependent, and that it is "no 5 per cent guarantee for a single
action, scenario, stack or future execution".

**B6-c. the correspondence table is now produced, not described.**
`analysis/order_within_arm.py --per-cell <path>` writes one row per cell: the
common band, the observed gap between the two best action means, the band's
verdict, the selected pair, and the p-value and verdict of each of the three
statistics. The printed shares are counts of those rows, which a reader checking
them no longer has to take on trust. The two criteria answer different
hypotheses and the file's header comment says which is which. Running it is part
of B4, and the CSV belongs in the archive.

**Cover letter.** The letter now carries one paragraph on the 7128-branch
campaign and the 55.9-against-27.9 reading on common cells, stating that the two
numbers answer different questions rather than that one method outperforms the
other, and "161 independent design points" is corrected to "161 distinct design
points", which is what the manuscript itself argues. It was shortened elsewhere
so that it did not grow.

---

## 6. Third pass, 2026-11-29 — B7: one real inconsistency and one source divergence

**B7-a. the supplement reported the old number under the new name. FIXED.**
§S13-E read "Randomisation inference against the constrained mechanism rejects
the sharp null of no assignment effect, on the pair the band judges, in 32 of 68
cells" — which is the pair-fixed, post-selection reading, printed under the name
of the test whose selection-aware answer is 38 of 68 in Table IV of the main
text. Two different numbers under one name is a consistency failure, and it was
mine. §S13-E now gives 38 of 68 as the selection-aware figure, names the
best-to-runner-up statistic that makes it so, gives 32 of 68 as the post-selection
reading and says it is the row Table IV prints beneath it, and states that the
conditional permutation test's like-for-like counterpart is the pair-fixed 32 of
68, because that test is pair-specific by construction.

**B7-b. the abstract was still unconditional. FIXED.** It read "a randomisation
test valid by the assignment mechanism". Removing the term `design-valid` from the
body did not remove the claim from the abstract. It now reads "a randomisation
test against the known assignment mechanism", which names the basis without
asserting unconditional validity that the exclusion dependence does not support.

**B7-c. the randomised-order arm had no row in the register. FIXED.** The
abstract's headline figures came from an arm `data_availability.csv` did not
mention, so `--package` could not have checked them. The register has a new
level-A row, `order_within_arm`, naming `bdg2-forder-s42`, the recompute command
and the per-cell correspondence table; it is 24 rows now, schema consistent, and
the data-availability statement names the randomised-order arm beside the
campaign and the seed arms. `package_reported_matrices.sh` packaged three
matrices and now packages twelve: without the campaign roots, three level-A rows
could not pass.

**B7-d. three generations of the manuscript source existed at once. FIXED.**
`paper/main.tex` carried today's text, `csc-iot-v2/paper/main.tex` was one
generation behind, and `csc-iot-v2/paper/submission-ready/main.tex` older still —
and `make_submission_folder.sh` builds from the second of those, so running it
would have packaged the stale text over a correct PDF. All three now carry the
same source, and §3 of `RELEASE_GATES_B4_B5.md` says to rebuild through the
builder rather than by copying files.

**Cover letter** is two pages again, with the campaign paragraph kept.

B4 and B5 remain open and are now written out command by command in
`RELEASE_GATES_B4_B5.md`. They cannot be run from here: this session reaches the
Mac, and the analysis host is reachable only from it.

---

## 7. B4 and B5 closed, 2026-11-29 --- and what B5 found

**B4 passes.** `analysis/order_within_arm.py` on `bdg2-forder-s42` under stack
`4df75e0d98c288c5`, recomputed on the host: band 19, selection-aware 38,
pair-fixed 32, three-action spread 63, band-only 0, over 68 rows of
`per_cell_68.csv`. Counted from the CSV rather than read off the printout: 68,
19, 38, 32, 63, 0. The analysis is deterministic -- the 2000 assignments per
cell were drawn when the schedule was made and are stored -- so this either
matches exactly or reveals a bug.

The recount also printed a closing claim the manuscript no longer makes
(`This is design-valid ... the one test that does not carry L-ORDER-001`) two
lines under the paragraph that qualifies it, and `EVIDENCE_AUDIT.md` still
carried the pre-correction table in its 17 November section, with 32 of 68
labelled design-valid and the band given as 19 of 72 = 26.4 per cent. That is
where the stray 26.4 per cent in circulation came from. Both repaired.

**B5 passes**, and only after repair. `--schema-only` had been passing all
along; it never executes a command, and the first run that did exposed this:

| what was wrong | why it mattered |
|---|---|
| level-A rows were resolved against `data/raw` on the analysis host | level A asserts recomputability from the archive; checking it on the host tests a weaker claim and would pass while a reader holding only the package was stuck. One `--raw` could not have worked anyway: the three reported matrices sit under three stack ids |
| seven recompute commands could not run at all | a flag that exists nowhere (`check_anchor.py --observability-audit`), missing positionals, a directory passed where a ledger CSV is read, a fixed output path under `paper/` |
| four level-A rows read per-branch `anchor.json`, `scenario.json`, `outcome.json` | the package carried none of them, so those rows passed on the host and failed from the archive. The archive now carries them, and `startup.json` besides, so the refusal that catches an ablation's name on a full-protocol run can still fire for a reader |
| `cost_sensitivity` named the two matrices where the cost term was never instrumented | it crashed with `KeyError: bandwidth` on the raw tree as well, so that command had never run. The price sweep is `d6-pilot-v2`'s result |
| `decision_methods` ran `evaluate.py` once per source run | correctly refused on `d45-matrix-v1`: 14 in-distribution points against the 58 equation (9) requires. The paper's fourth block is the transfer block, one invocation with `--transfer-root` |
| `bdg2-reset-s42` has no `jobs.csv` and must not | its result is categorical and read from `prefix_exclusions.json`, which the package did not carry; from the archive the arm whose finding is "nothing here is licensed" read as an arm whose scoring had been skipped |
| the branch index globbed `[as]*-*` | the campaign's branches are named `c01-a02-NO_OP-r01`, so every campaign matrix would have shipped an empty index while the branch total appeared to count twelve |
| `structural.csv` for `d6-pilot-v2` existed nowhere | an input to `value_of_protocol` that no documented step produced; the packaging wrapper now writes it |
| three scripts failed sibling imports under `-I` | `evaluate.py` had the `sys.path` insert below the import it exists to enable; `regime_holdout.py` and `structural_signtest.py` had none |

Final state: `PASS: every row claiming public reproducibility recomputed`,
exit 0. Twenty level-A rows pass, `accounting_audit` passes at level B, the two
RCAEval rows stay `unverified` until `--rcaeval-root` is given, and
`predictor_retrain` is skipped by its own declaration as needing the analysis
host. The package is 513 MB unpacked, 22 MB as the tarball, 15246 branch
directories indexed.

The manuscript's data-availability statement now says that every row claiming
public reproducibility recomputed against the published package, which is a
statement of fact as of this run and was not one before it.

**What remains:** Zenodo, the DOI through `scripts/set_archive_doi.py`,
`scripts/audit_repo.sh`, `scripts/make_submission_folder.sh`, ORCID, both
authors on the AI-use declaration, the one flagged bibliography entry, and the
merged proof.

---

## 8. External audit of 2026-12-08: what was accepted, what was refused

Four of the audit's blockers were real contradictions between documents and are
fixed. The scores and the probability ranges in it are one reader's judgement and
are recorded as that, not acted on.

**A1 accepted.** Supplement S13.F said "The resolvability verdict is conservative
in consequence" while Section VII of the main text says the net direction of bias
in between-action comparisons is not identified. The supplement drew the
inference the main text refuses. S13.F now carries the main text's wording and
says so.

**A2 accepted.** S3.B said calibration and test anchors come from "disjoint seed
blocks" and S4.G spoke of "unseen seeds", while S12 says one master seed drives
all three matrices with no independent seed replication. Both are true of
*derived* per-scenario streams and false of independent replications. The four
terms -- master seed, derived scenario seed, replay repetition, independent seed
replication -- are now defined once where the master seed is declared, and the
two earlier passages say "derived".

**A4 accepted, and the defect was larger than reported.** The main text called
the randomisation test "multiplicity-controlled". It is not: the randomisation
arm tests each cell at p <= 0.05 against that cell's own 2000-assignment
reference set with no correction across the 68 cells, and the Holm control over
three pairs belongs to the conditional permutation test in
`paired_comparator.py`. The phrase is removed and a new supplement subsection
states which procedure controls which family, including the exact two-sided floor
of 0.10 at three repeats that makes a three-repeat matrix UNAVAILABLE rather than
negative, and that the 38-of-68 against 19-of-68 comparison needs no across-cell
correction because both sides count cells under their own criterion on one
denominator.

**A5 accepted.** Three errors in the cover letter, one of them a misstated
result. "161 design points and three fault mechanisms" -- Table I has five
(D1, D3, D4, D5, D6). "45 of 60" sat immediately after the 8118-branch count,
where it belongs to the audited single-scenario run. "Changes no winner" --
the position adjustment changes no winner among the 19 cells the band resolves
and changes 8 of 72 overall, which the letter now states in full. The seed
sentence is scoped to the three reported matrices, with the five derived-seed
arms named as the nearest thing to a replication.

**B1 accepted.** Kalibera and Jones, ISMM 2013, was absent, and it is the nearest
methodological work to this paper's question: variance components of repeated
executions and how many repetitions a comparison needs. Both candidate DOIs in
circulation resolve to one Crossref record, each listed as the other's
alternative id; the entry uses 10.1145/2464157.2464160, pages 63--74, verified at
Crossref rather than from memory. The differentiating sentence says what that
literature does not ask: whether the compared executions were entitled to be
compared, since it treats runs as exchangeable realisations of their
configurations -- which, for recovery actions from a shared decision state, is
the premise under test.

**Refused, with reasons.**

*Moving Section III and Figure 1 to the supplement (C1, C2).* The audit is right
that CSC's specification competes for attention with the methodology, and about
210 words of it have been cut here instead. Moving it wholesale is refused for a
concrete reason, not a preference: Section VII references \eqref{eq:scm},
\eqref{eq:int}, \eqref{eq:crc} and \eqref{eq:loss}, so the equations would have
to be duplicated or those passages rewritten, a day before freeze, for a
presentational gain the framing sentence on page 1 already obtains.

*The RCAEval preprint arXiv:2609.27069.* Not cited, because it could not be
verified from here. An unverifiable citation is worse than a missing one.

*Rewriting the abstract.* The proposed version drops the two degenerate
comparisons. A negative result in the abstract buys more credit with a
dependability editor than a tidier number list.

*Action-specific dispersion (P0.3).* Worth doing and not done: the band is
already reported under four readings including the worst single cell at 2.8x the
pooled value, which bounds heterogeneity across cells but not across actions. If
it is run, it belongs in the supplement and changes no headline figure. Named as
open rather than quietly skipped.

Page count after this round: main 13, supplement 11. The supplement grew by one
page and carries no page charge.
