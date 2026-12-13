# RELEASE_GATES_B4_B5.md — the two remaining gates, command by command

Written 2026-11-29. Everything here is **read-only with respect to the
experiment**: no runner, no container, no netem, no NATS, nothing under
`data/raw/*/[0-9a-f]*/` is written. The only files created are under
`data/derived/` and `dist/`. Nothing in these steps can disturb a run in
progress; if one is in progress, these still only read its finished branches.

If any step prints something other than what is written here, stop at that step
and report it. Do not "fix forward" on the analysis host.

---

## 0. The analyser on the host is older than the one these numbers come from

`--per-cell` exists only in commit `6434668`. The host must have it, or B4
measures nothing.

**On the Mac**, in the repo:

```bash
cd ~/"Science Article 2025-/Counterfactual Shadow Control Uncertainty-Aware Proactive SelfHealing for Mobile Edge IoT Systems/csc-iot-v2"
git log --oneline -5
git push origin main
```

**On the host:**

```bash
ssh cybernord
cd ~/csc-iot          # the default DEST of scripts/deploy_to_host.sh
git status --short    # MUST be empty. If it is not, stop and send me the output.
git fetch origin
git log --oneline HEAD..origin/main      # what is about to arrive
git pull --ff-only origin main
git log --oneline -1                     # expect 6434668 or later
```

`data/raw` is not tracked (deploy_to_host.sh excludes it), so a pull cannot
touch experimental data. These commits touch `analysis/*.py`, `scripts/
package_reported_matrices.sh`, `data_availability.csv` and documentation only —
no file the runner executes.

If you would rather not pull on the host, copy the one file instead, accepting
that the host's tree is then dirty:

```bash
# on the Mac, from the repo root
scp csc-iot-v2/analysis/order_within_arm.py cybernord:~/csc-iot/analysis/order_within_arm.py
scp csc-iot-v2/data_availability.csv        cybernord:~/csc-iot/data_availability.csv
scp csc-iot-v2/scripts/package_reported_matrices.sh cybernord:~/csc-iot/scripts/package_reported_matrices.sh
```

---

## 1. B4 — the independent recount of the randomised-order arm

### 1.1 Find the arm without typing a stack hash

```bash
cd ~/csc-iot
find data/raw -maxdepth 2 -type d -name 'bdg2-forder-s42' \
     -not -path '*_quarantine*' -not -path '*_legacy*'
```

Exactly one path must print. **Two paths means two substrates produced the arm —
stop there**, that is the failure `package_reported_matrices.sh` refuses on, and
it would silently attribute the result to hardware that did not run it.

```bash
ROOT=$(find data/raw -maxdepth 2 -type d -name 'bdg2-forder-s42' \
            -not -path '*_quarantine*' -not -path '*_legacy*')
echo "$ROOT"
ls -l "$ROOT"/jobs.csv "$ROOT"/order_schedule.json "$ROOT"/matrix.json
```

### 1.2 The recount

```bash
mkdir -p data/derived
python3 -I analysis/order_within_arm.py "$ROOT/jobs.csv" \
    --schedule "$ROOT/order_schedule.json" \
    --per-cell data/derived/per_cell_68.csv \
  | tee data/derived/order-within-forder-recount.txt
```

Pure Python over one CSV plus the stored reference set; seconds to a few
minutes. It is **deterministic** — the 2000 assignments per cell were drawn when
the schedule was made and are stored in `order_schedule.json`, so there is no
RNG at analysis time. Either it reproduces the figures exactly or there is a
bug; "close enough" is not an outcome this gate admits.

Expected, from the manuscript's Table IV:

```
   top pair, SELECTION-AWARE (the reportable one):  38 of 68 = 55.9%
   top pair, pair fixed from the observed means:    32 of 68 = 47.1%   <-- post-selection
   spread over all three actions:                   63 of 68 = 92.6%
   ...
   WHAT THE EXCLUSIONS COST ... 4 of 72 cells are affected here.
   ON THE SAME 68 CELLS, so the denominators match:
     resolved at the band                19 of 68 = 27.9%
     randomisation test, selection-aware 38 of 68 = 55.9%
   per-cell correspondence table written to data/derived/per_cell_68.csv (68 rows).
```

### 1.3 Check the counts against the table rather than against the printout

The point of the CSV is that the five shares are counts of rows you can add up
yourself. This reads only the CSV and knows nothing about the expected answers:

```bash
python3 -I - data/derived/per_cell_68.csv <<'PY'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1])))
tot = lambda k: sum(int(r[k]) for r in rows)
print("rows                          ", len(rows))
print("band resolves                 ", tot("band_resolves"))
print("test rejects, selection-aware ", tot("test_rejects_top_selection_aware"))
print("test rejects, pair fixed      ", tot("test_rejects_top_pair_fixed"))
print("test rejects, three-action    ", tot("test_rejects_spread"))
print("band resolves, test does not  ",
      sum(1 for r in rows
          if int(r["band_resolves"]) and not int(r["test_rejects_top_selection_aware"])))
PY
```

Must print **68, 19, 38, 32, 63, 0**. Any other value: send me the CSV and the
text file, and change nothing in the manuscript until it is understood.

### 1.4 Bring both files back

```bash
# on the Mac
cd ~/"Science Article 2025-/Counterfactual Shadow Control Uncertainty-Aware Proactive SelfHealing for Mobile Edge IoT Systems/csc-iot-v2"
mkdir -p data/derived
scp cybernord:~/csc-iot/data/derived/per_cell_68.csv data/derived/
scp cybernord:~/csc-iot/data/derived/order-within-forder-recount.txt data/derived/
```

`per_cell_68.csv` goes into the archive: it is the correspondence table the
register's `order_within_arm` row names.

---

## 2. B5 — the package and the register audit

### 2.1 Build the package

```bash
ssh cybernord
cd ~/csc-iot
git status --short                      # clean
bash scripts/package_reported_matrices.sh
```

This now packages twelve matrix roots, not three: the three the Results tables
rest on, plus the campaign — `bdg2-f-s42`, `bdg2-quiescence-s42`,
`bdg2-reset-s42`, the five `bdg2-d-k*-s42` seed arms and `bdg2-forder-s42`. Three
of the register's level-A rows (`mode_comparison`, `seed_variance`,
`order_within_arm`) name those roots, so a package without them could not satisfy
the data-availability statement. The matrices go in one call on purpose:
`make_data_package.sh` clears `dist/zenodo-data` when it starts, so a second call
would delete the first package instead of adding to it.

It refuses rather than guesses. Expected tail:

```
branch total (expected 15246 = 8118 reported + 7128 campaign):
15246
RESULTS.md: corrected (0.1011 present; 0.1174 only in the correction note)
placeholder scan (must print nothing):
tarball: dist/csc-iot-data.tar.gz
```

A matrix name found under zero or several stack ids stops the run with the
candidates printed. That is the right behaviour; do not pick one by hand without
deciding which substrate the paper reports.

### 2.2 The register audit, against the package rather than the schema

```bash
RAW=$(dirname "$ROOT")        # data/raw/<stack>; $ROOT from step 1.1
echo "$RAW"
python3 -I scripts/audit_data_availability.py \
    --package dist/zenodo-data \
    --raw "$RAW" \
    --timeout 1800 \
  | tee data/derived/data-availability-report.txt
echo "exit: $?"
```

It writes `data_availability_report.json` and exits non-zero if any row claiming
public reproducibility fails. The register has 24 rows: 20 level A, 3 level B, 1
level C. The three level-B rows — `rcaeval_hit1_flip`, `rcaeval_replication`,
`accounting_audit` — are expected to come back `partial`, because they need
RCAEval's own release or the per-branch tree, which the manuscript says in the
data-availability statement. Add RCAEval if the release is on the host:

```bash
python3 -I scripts/audit_data_availability.py --package dist/zenodo-data \
    --raw "$RAW" --rcaeval-root /path/to/RCAEval --timeout 1800
```

**Every level-A row must come back `pass`.** A level-A row that fails is a
statement in the paper that the archive does not support; that is a blocker, not
a note.

### 2.3 Ship the archive and carry the DOI back

Upload `dist/csc-iot-data.tar.gz` plus the source tree to the existing Zenodo
record as a **new version**, then, on the Mac:

```bash
cd ~/"Science Article 2025-/Counterfactual Shadow Control Uncertainty-Aware Proactive SelfHealing for Mobile Edge IoT Systems/csc-iot-v2"
python3 scripts/set_archive_doi.py <new-record-id> <new-version>   # e.g. 23900000 0.8
bash scripts/audit_repo.sh
```

`set_archive_doi.py` refuses unless the old identifier is found exactly where it
is expected, so a half-applied rename cannot pass. It exists because the DOI was
once corrected by hand in `paper/submission-ready/cover_letter.md`, which
`make_submission_folder.sh` wipes and re-copies from `submission-ready-keep/`,
so every rebuild restored the wrong identifier. Do not edit the DOI by hand
anywhere.

Then verify the DOI resolves to the new version in a browser before it goes into
the submission.

---

## 3. Rebuild the submission folder, and why

The sources were out of step in three places until today: `paper/main.tex`,
`csc-iot-v2/paper/main.tex` and `csc-iot-v2/paper/submission-ready/main.tex`
were three different generations, and `make_submission_folder.sh` builds from the
second of those. All three now carry the same text. After the DOI change, run the
builder **on the Mac** (it needs a TeX installation and it `rm -rf`s its output
directory, which the folder bridge cannot do):

```bash
bash scripts/make_submission_folder.sh
cd paper/submission-ready
pdfinfo main.pdf | grep Pages          # 13
pdfinfo supplement.pdf | grep Pages    # 10
python3 -I check_abstract.py main.tex main.pdf
shasum -a 256 main.pdf supplement.pdf cover_letter.docx
```

Compare those three hashes with `VERSION.txt` in the same folder, and open page 1
and Table IV before uploading anything. `main-camera-ready.pdf` is regenerated by
the builder; the submitted file is `main.pdf`.

---

## 4. What remains after these two gates

- ORCID for R. Zinko in the portal.
- Both authors confirming the AI-use declaration as written in the manuscript.
- The one flagged bibliography entry: the 2026 systematic review whose abstract
  was read on the publisher page rather than retrieved in the build environment.
- The portal's merged proof PDF opened and its pages counted before Submit.

Then the files are frozen. A further stylistic observation is not grounds to
reopen a closed item.
