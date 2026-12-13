#!/usr/bin/env bash
# Invariants that have each been silently reverted at least once.
#
# Every check below corresponds to a real regression in this project, caused the
# same way: an archive unpacked over the repository carried an older copy of a
# file that had been fixed here. The individual fixes were fine; discovering
# them one failed build at a time was not. This runs in a second.
set -uo pipefail

# pdftotext on a file that lives on a mounted filesystem can come back empty or
# short for a moment after the file is written, and each process has its own view
# of that cache, so a read-back check inside the build does not protect a check
# run from a separate process afterwards. Two guards failed three times on
# documents that were correct. Retry until the page has letters in it, and fail
# only if it never does: a guard that fails at random is worse than no guard,
# because it teaches people to re-run the audit until it passes.
pdfpage() {
  local f="$1" first="$2" last="$3" out=""
  for _ in $(seq 1 20); do
    out=$(pdftotext -f "$first" -l "$last" "$f" - 2>/dev/null || true)
    case "$out" in *[A-Za-z]*) printf '%s' "$out"; return 0;; esac
    sleep 0.5
  done
  return 1
}
# The guards run inside `bash -c`, which is a fresh shell and does not inherit
# functions. Without this export every guard that calls pdfpage fails with
# "command not found", which looks exactly like the failure it was added to fix.
export -f pdfpage

fail=0
failed_checks=()
chk() { # chk <description> <test-command...>
  local desc="$1"; shift
  if "$@" >/dev/null 2>&1; then printf '  ok    %s\n' "$desc"
  else printf '  FAIL  %s\n' "$desc"; fail=1; failed_checks+=("$desc"); fi
}

echo "repository invariants"
chk "go.mod requires the NATS adapter"            grep -q 'nats-io/nats.go' go.mod
chk "go.sum present"                              test -f go.sum
chk "Dockerfile base matches the go directive"    bash -c '
    req=$(awk "/^go /{print \$2; exit}" go.mod)
    img=$(awk -F= "/^ARG GO_VERSION/{print \$2}" deploy/go.Dockerfile)
    case "$req" in "$img"*) exit 0;; *) exit 1;; esac'
chk "Dockerfile copies go.sum"                    grep -q 'COPY go.mod go.sum' deploy/go.Dockerfile
chk "Dockerfile honours GO_TAGS"                  grep -q 'tags "\${GO_TAGS}"' deploy/go.Dockerfile
chk "Dockerfile is not named *.go"                bash -c '! ls deploy/*.go >/dev/null 2>&1'
chk "netem script splits the @ifNN suffix"        grep -qF '/[@:]/' scripts/netem_smoke.sh
chk "netem script checks the control/bus interface" grep -q 'leaked onto the bus interface' scripts/netem_smoke.sh
chk "netem shapes the sender rather than reverse ACK path" grep -q 'SVC:-device-sim' scripts/netem_smoke.sh
chk "netem seed is fixed and recorded"            grep -q 'NETEM_SEED:-424242' scripts/netem_smoke.sh
chk "transport registry refuses unknown kinds"    grep -q 'not compiled into this binary' internal/bus/factory.go
chk "nats adapter is behind a build tag"          head -1 internal/bus/nats.go | grep -q 'go:build nats'
chk "stackstamp requires an explicit -bus"        grep -q '\-bus is required' cmd/csc-stackstamp/main.go
chk "reportable guard rejects the dev bus"        grep -q 'stdlib-tcp' check_reportable_stack.py
chk "terminology guard covers the md docs"        grep -q 'RESEARCH_SPEC.md' paper/check_stale.py
chk "citation guard checks literature.csv"        grep -q 'literature.csv' paper/check_citations.py
chk "netem script can keep the qdisc (KEEP=1)"    grep -q 'KEEP=1: leaving the qdisc' scripts/netem_smoke.sh
chk "stack-nats applies impairment first"         grep -q 'stack-nats: netem-apply' Makefile
chk "framed RPC does not block reportability"     bash -c '! grep -q "rpc_type.*stdlib-framed-tcp" <<<"$(sed -n "/^DEV_ONLY/p" check_reportable_stack.py)"'
chk "stamp records notes separately from blockers" grep -q 'Notes  ' cmd/csc-stackstamp/main.go
chk "device-sim joins the barrier (nats stack)"   grep -q 'events-per-epoch' docker-compose.nats.yml
chk "device-sim reaches the control plane"        grep -q 'device-gateway, control' docker-compose.nats.yml
chk "epoch markers ride the data path"            grep -q 'Marker closes an epoch IN BAND' cmd/csc-node/main.go
chk "orchestrator refuses an undrained anchor"    grep -q 'refusing to fingerprint an undrained transport' cmd/csc-orchestrator/main.go
chk "orchestrator is built with the nats tag"     grep -q 'run -tags=nats ./cmd/csc-orchestrator' Makefile
chk "nats port is reachable from the host"        grep -q '"4222:4222"' docker-compose.nats.yml
chk "stackstamp scans every interface"            grep -q 'scans every interface' cmd/csc-stackstamp/main.go
chk "nats Subscribe flushes before returning"     bash -c 'awk "/func .n .natsBus. Subscribe/,/^}/" internal/bus/nats.go | grep -q FlushTimeout'
chk "branch actions require acknowledgements"     grep -q 'SubjectControllerActionAcks' cmd/csc-orchestrator/main.go
chk "reportable branches recreate topology"       grep -q 'force-recreate' scripts/m2prime_nats_matrix.sh
chk "local matrix refuses to impersonate NATS"    grep -q 'local stdlib-TCP diagnostic runner' scripts/m2prime_matrix.sh
chk "M2 diagnostic is not named J_obs"            grep -q 'never the manuscript.*J_obs' analysis/m2prime_report.py
# Called the helper by the wrong name and passed the test as one quoted string.
# Bash reported 'check: command not found', the script does not run with -e, and
# the failure counter was never touched -- so this line printed an error after
# REPO AUDIT OK and could never fail. A guard that cannot fail is not a guard.
chk "negative transport tests excluded from the nats build" \
  bash -c 'head -1 internal/bus/factory_notags_test.go | grep -q "go:build !nats"'

# Protocol 0.10. The structural model failed its preregistered sign test because
# the only rate observables were cumulative; these four lines are the fix, and a
# stale binary or a stale feature extractor would silently reinstate the failure.
chk "gateway reports a windowed arrival rate"     grep -q 'ingress_accepted_last_epoch' cmd/csc-node/main.go
chk "edge reports a windowed service rate"        grep -q 'served_last_epoch' cmd/csc-node/main.go
chk "features expose the windowed rates"          grep -q 'system_accepted_last_epoch' analysis/features.py
chk "features flag a missing windowed rate"       grep -q 'has_windowed_serve' analysis/features.py
chk "the structural model reads the windowed rate" grep -q 'system_accepted_last_epoch' analysis/structural.py
chk "the sign test is the declared structural test" grep -q 'surviving ALL FOUR bands' analysis/structural_signtest.py
# The nightly wrapper passed two pre-0.8 flags to the accounting audit, argparse
# rejected them, and '||' printed one line instead of stopping. The audit had
# never run in any nightly. A guard that cannot pass is worse than no guard.
chk "the nightly audit passes no obsolete flags" \
  bash -c '! grep -q "audit_accounting.py.*--healthy-anchors" scripts/run_nightly.sh'
chk "a failed accounting audit stops the analysis" grep -q 'audit-failed' scripts/run_nightly.sh
# Severity and workload were indexed by the same counter, so only three of nine
# combinations could appear and the two factors were aliased. Latent at one
# workload level; active the moment workload becomes a factor.
chk "severity and workload advance on different strides" \
  grep -q 'len(SEVERITY_LEVELS)) % len(workloads)' scripts/gen_scenarios.py
chk "the generator refuses aliased factors"       grep -q '_refuse_aliased_factors' scripts/gen_scenarios.py
# Sized as a leftover, the calibration split gives n=1, tau_hat=-inf, and a
# controller that abstains everywhere -- an artefact that reads as a finding.
chk "calibration runs are allocated first, not left over" \
  grep -q 'cal_runs=CAL_RUNS' analysis/predictor.py
chk "the calibration size is derived from equation 9" \
  grep -q 'def min_calibration_runs' analysis/predictor.py
# A workload level cannot be calibrated from a file that needs its own budget to
# exist. The escape is narrow and every part of it has to be present, or either
# the deadlock returns or a placeholder budget reaches a results table.
chk "the budget deadlock has a stamped escape"     grep -q 'for_calibration' scripts/gen_scenarios.py
chk "the runner carries the calibration stamp"     grep -q 'budget-calibration' scripts/m2prime_nats_matrix.sh
chk "the objective refuses a calibration matrix"   grep -q 'budget-calibration' analysis/jobs.py
chk "aliasing needs two levels on both factors"    grep -q 'min(count.values()) < 2' scripts/gen_scenarios.py
# Two scripts lost their executable bit to an in-place rewrite and the deploy
# failed with a bare "Permission denied", which names the symptom and not the
# cause. The deploy no longer depends on the bit; this reports it anyway.
chk "every script keeps its executable bit" \
  bash -c 'for f in scripts/*.sh; do [ -x "$f" ] || { echo "not executable: $f"; exit 1; }; done'
chk "the deploy does not depend on an executable bit" \
  grep -q 'bash scripts/audit_repo.sh' scripts/deploy_to_host.sh
# A dry run exercises the decision pipeline on a set too small to carry the
# guarantee. It must be impossible to mistake its output for a measurement.
chk "a dry run stamps its rows unreportable"      grep -q 'reportable.: 0 if args.dry_run' analysis/evaluate.py
chk "both readings of the no-gate ablation exist" grep -q 'a1b_no_gate_at_all' analysis/policies.py
chk "C(NO_OP) is zero by definition"              grep -q 'cost = {"NO_OP": 0.0}' analysis/evaluate.py
# A direct matrix invocation required STACK_ID exported by hand, and failed with
# "run make stack-nats first" on a stack that was already up and validated.
chk "the matrix derives its own stack id" \
  grep -q 'STACK_ID:-\$LIVE_STACK' scripts/m2prime_nats_matrix.sh
# rsync --delete destroyed host-generated work inside a synced directory twice:
# logs/ first, then the scenario sets drawn on the host.
chk "the deploy protects host-generated scenario sets" \
  grep -q "protect configs/scenarios" scripts/deploy_to_host.sh
# bin/ is not synced, so a deploy that carried newer sources left a stale binary
# and the runner refused to start -- correctly, but a round trip too late.
chk "the deploy rebuilds the host binaries" \
  grep -q 'make build TAGS=nats' scripts/deploy_to_host.sh
# A non-interactive ssh reads no profile, so a Go under /usr/local/go is absent
# and the build failed with 'go: command not found' on a host where go works.
chk "the host build runs in a login shell" \
  grep -q "bash -lc" scripts/deploy_to_host.sh
# Only EXPERIMENT= worked, so passing the name positionally used the default and
# the append-only guard refused a directory nobody had asked for.
chk "the matrix accepts its name positionally" \
  grep -q 'EXPERIMENT="\$1"' scripts/m2prime_nats_matrix.sh
# Three matrices were once launched at once on one Docker stack. Every branch
# recreates the topology, so concurrent runs void each other's data.
chk "the nightly refuses a concurrent run" \
  grep -q 'is still running (pid' scripts/run_nightly.sh
# A stale STACK_ID left in a shell stamped a run with a stack id from five days
# earlier. The id is derived; an environment value that disagrees is refused.
chk "the nightly refuses a mismatched STACK_ID" \
  grep -q 'but the validated stack is' scripts/run_nightly.sh
chk "the matrix refuses a mismatched STACK_ID" \
  grep -q 'but the validated stack is' scripts/m2prime_nats_matrix.sh
# Voiding by hand with a loop of mv once moved a LIVE run's log and data out from
# under it, leaving a finished-looking name over a branch still in progress.
chk "voiding a run is a script, not a loop of mv"  test -x scripts/void_run.sh
chk "voiding refuses a live run"                   grep -q 'Voiding a live run' scripts/void_run.sh
chk "voiding is recorded in a ledger"              grep -q 'LEDGER.md' scripts/void_run.sh
chk "the status listing skips voided runs"         grep -q 'case "\$name" in _\*)' scripts/run_nightly.sh
# A budget was once read from a run still in progress: 20 of 40 pre-fault
# branches produced a plausible number from half a measurement, and a budget is
# frozen and then scores every later Y.
chk "calibration refuses an incomplete run" \
  grep -q 'branches are present, so this' analysis/calibrate_budget.py
# budgets.json is read by the runner and the generator, so it is recorded with
# provenance rather than hand-edited, and an existing level is not overwritten
# without --replace, because replacing one supersedes every result that used it.
chk "budgets are recorded with provenance"        grep -q 'healthy_fraction_over_budget' analysis/calibrate_budget.py
chk "replacing a frozen budget needs a flag"      grep -q 'needs --replace and a' analysis/calibrate_budget.py
# One script runs the analysis in the order the protocol requires, so the order
# cannot drift between runs and a failed gate stops what depends on it.
chk "the analysis order is a script"              test -x scripts/analyze_matrix.sh
chk "a failed audit stops the analysis report"    grep -q 'Nothing below this line is reportable' scripts/analyze_matrix.sh
chk "a failed leakage test is flagged in the report" grep -q 'is not evidence' scripts/analyze_matrix.sh
# Choosing the wrong action and declining to choose are different failures: the
# first is the predictor, the second is the gate. A pooled rate conflates them.
chk "accuracy when acting is reported separately" grep -q 'CRA_eta_acted' analysis/evaluate.py
# D1 and D3 alone made rerouting almost always right, so a one-line threshold
# attained the oracle bound and the comparison had nothing to separate.
chk "a mechanism where rerouting is harmful exists"  grep -q 'D4' scripts/gen_scenarios.py
# Neither D1/D3 nor D4/D5 contains a regime where THROTTLE is correct, so the one
# action with a non-zero cost was never worth paying for and no method was tested
# on the decision it exists to make. D6 removes the routing escape entirely.
chk "a mechanism where throttling is correct exists"  grep -q '"D6"' scripts/gen_scenarios.py
chk "D6 levels the two paths rather than lowering one" \
  grep -qF 'rec["relief_degraded_serve"] = sev' scripts/gen_scenarios.py
chk "D6 states its expected best action before it ran" \
  grep -q 'PREREGISTERED EXPECTATION' scripts/gen_scenarios.py
chk "a mechanism upstream of every edge exists"      grep -q 'degrade-admit-at-epoch' cmd/csc-node/main.go
chk "the gateway fault is not the throttle action"   grep -q 'func effectiveAdmitCap' cmd/csc-node/main.go
chk "the audit skips the edge bound when no edge is faulted" \
  grep -q 'edge_faulted' analysis/audit_accounting.py
chk "decision methods can be scored on a second matrix" \
  grep -q 'transfer-root' analysis/evaluate.py
# The fault check was edge-only, so the first D5 branch was refused for running
# a healthy edge -- which is what D5 declares. Loosening it would have let a
# gateway mechanism run as a healthy prefix; it is mechanism-aware instead, and
# it now also verifies the relief path, without which D4 degenerates into D1.
chk "the fault rule lives in exactly one module"      test -f analysis/faultcheck.py
chk "the runner delegates to it"                     grep -q 'import faultcheck' scripts/m2prime_nats_matrix.sh
chk "the accounting audit delegates to it"           grep -q 'faultcheck.verify' analysis/audit_accounting.py
chk "the fault rule is not written out twice" \
  bash -c '! grep -q "degraded_serve\", \"edge00" scripts/m2prime_nats_matrix.sh'
chk "the fault rule verifies the relief path"        grep -q 'relief path' analysis/faultcheck.py
chk "the fault rule verifies the gateway fault"      grep -q 'degrade_admit_at_epoch' analysis/faultcheck.py
chk "a missing observable is refused, not defaulted" grep -q 'no node reports' analysis/faultcheck.py
chk "a mechanism with no fault anywhere is refused" \
  grep -q 'neither an edge fault nor a gateway fault' analysis/faultcheck.py
chk "the fault rule has its own fixtures"            test -f tests/test_faultcheck.py
# The THROTTLE check compared the observed admission limit against the action's
# value alone and failed all 12 THROTTLE branches of every D5 scenario, which
# were admitting the tighter of the fault and the action exactly as designed.
chk "the admission check knows the gateway fault can bind" \
  grep -qF 'expected = min(expected, fault_cap)' analysis/m2prime_report.py
chk "the admission limit is named once"              grep -q 'THROTTLE_ADMIT = 50' analysis/m2prime_report.py
chk "the admission rule has its own fixtures"        test -f tests/test_admit_limit.py
# The epoch-boundary drain asked for the tighter of the action and the fault;
# the live ingress path read the action alone, so under NO_OP (action = -1)
# every arrival was forwarded and the D5 fault did nothing at all.
chk "both admission paths ask for the effective cap" \
  bash -c '[ "$(grep -c "effectiveAdmitCap(admitCap.Load(), admitFaultCap.Load())" cmd/csc-node/main.go)" -ge 3 ]'
chk "the effective cap has a go test"                test -f cmd/csc-node/admit_test.go
# The cap bounds what the gateway FORWARDED; ingress_accepted counts arrivals,
# and bounding arrivals by an admission cap compares two different quantities.
chk "the gateway bound is on forwarded work" \
  grep -q 'forwarded = accepted - residual' analysis/audit_accounting.py
# The onset epoch is charged at the healthy rate: the gateway's fault limits
# ARRIVALS, which can reach it before the boundary that applies the fault, so
# charging that epoch at the cap made the bound one cap too tight and refused
# 228 correct branches. The edge bound keeps onset-1: it limits SERVING, which
# happens at the boundary with the fault already in force.
chk "the gateway bound is a testable function"       grep -q 'def gateway_forward_bound' analysis/audit_accounting.py
chk "the gateway bound charges the onset epoch as healthy" \
  grep -qF 'healthy = min(serving, onset)' analysis/audit_accounting.py
chk "the edge bound still charges from onset-1" \
  grep -qF 'healthy_epochs = min(serving, max(0, onset - 1))' analysis/audit_accounting.py
chk "the gateway bound has its own fixtures"         test -f tests/test_gateway_bound.py
# Extracting the bound left a NameError in the function that calls it, and the
# fixtures for the bound could not see it: a test of a helper is not a test of
# the code path. audit() is now executed against synthetic branches.
chk "audit() itself is exercised by fixtures"        test -f tests/test_audit_end_to_end.py
chk "the fixtures call audit, not only its helpers"  grep -q 'A.audit(' tests/test_audit_end_to_end.py
# A gateway admission fault defers work under every action, NO_OP included, and
# C(NO_OP) = 0 by definition. The node reports which limiter bound each deferred
# event, because that is known only at the moment of deferral.
chk "deferral is attributed to a limiter in the node" \
  grep -q 'admission_deferred_by_action_total' cmd/csc-node/main.go
chk "the objective charges only action-caused deferral" \
  grep -q 'admission_deferred_by_action_total' analysis/jobs.py
chk "a run without the split is flagged, not silently mixed" \
  grep -q 'has_deferral_split' analysis/jobs.py
chk "the split must account for every deferred event" \
  grep -q 'by fault != ' analysis/audit_accounting.py
chk "NO_OP charged with displaced work is refused" \
  grep -q 'C(NO_OP) = 0 by definition' analysis/audit_accounting.py
chk "the attribution rule has a go test"             grep -q 'TestDeferralAttribution' cmd/csc-node/admit_test.go
# C(a) is declared over added latency, resource, bandwidth and disruption, and
# only disruption was ever measured. The calibration split then reported
# C(REROUTE) = 0.000 -- the objective declared rerouting free, and REROUTE won
# almost every contrast on three matrices. That is a property of the
# instrumentation, not of the action.
chk "the node reports its own cpu accounting"        grep -q 'cpu_usec_total' cmd/csc-node/main.go
chk "the node counts what it publishes"              test -f internal/bus/counting.go
# The counter is read by runGateway and runEdge, which are separate functions.
# Declared inside main it compiled for main alone and the build failed at both
# call sites -- a Go change costs a round trip to the host, which is the only
# machine in this workflow with a toolchain.
chk "the bus counter is visible to every role"       grep -q '^var counted \*bus.Counting' cmd/csc-node/main.go
chk "cpu accounting reads both cgroup versions"      grep -q 'cpuacct.usage' internal/sysusage/cpu.go
chk "an unreadable cgroup is reported, not zeroed"   grep -q 'CPUSourceNone' internal/sysusage/cpu.go
chk "the cost term composes the measured components" grep -q 'COST_COMPONENTS_MEASURED = ("disruption", "resource", "bandwidth")' analysis/jobs.py
chk "the resource normaliser is a declared tier size, not the nodes that answered" \
  grep -qF 'cpu_usec / (SERVICE_TIER_NODES * wall_usec)' analysis/jobs.py
chk "added_latency is excluded by argument, not dropped" \
  grep -q 'COST_COMPONENT_EXCLUDED_BY_ARGUMENT' analysis/jobs.py
chk "a silent node leaves the component unmeasured"  grep -q 'if cpu_nodes and not silent' analysis/jobs.py
chk "the cost term has its own fixtures"             test -f tests/test_cost_term.py
# The measured resource component moves by 0.0001 between NO_OP and REROUTE: a
# container's CPU is dominated by its idle loop. The price of holding a node open
# is therefore an assumption, swept and reported as such, and kept OUT of J_obs.
chk "the price of recruited capacity is swept, not assumed" test -f analysis/cost_sensitivity.py
chk "the swept price never enters J_obs" \
  bash -c '! grep -q "cost_sensitivity" analysis/jobs.py'
chk "the sweep says it is an assumption"             grep -q 'ASSUMPTION with a reported range' analysis/cost_sensitivity.py
# The first sweep divided the price by (EDGES-1), which capped its effect on J
# below the gap it was meant to close: "no crossing at any price" was then a
# property of the normaliser. The sweep prints its own ceiling now.
chk "the price is per recruited edge"               grep -qF 'min(1.0, p * recruited(obs[b]))' analysis/cost_sensitivity.py
chk "the sweep prints the ceiling a price can reach" grep -q '0.0667 x p' analysis/cost_sensitivity.py
chk "the sweep has its own fixtures"                test -f tests/test_cost_sensitivity.py
# analysis/statistics.py is a project module -- make analyze runs it -- and Python
# puts a script's own directory first on sys.path, so any script in analysis/ that
# writes `import statistics` gets it instead of the stdlib and dies on pandas.
# jobs.py already carried a local mean() with a comment naming this; the next file
# was written without reading it, so the rule is a guard now rather than a comment.
chk "no analysis script imports a shadowed stdlib module" \
  python3 scripts/check_stdlib_shadowing.py
chk "deferral under a declared gateway fault is allowed" \
  grep -q 'gw_limits_admission' analysis/audit_accounting.py
# intelligence/tests was the only path collected, so analysis/test_features.py
# and analysis/test_objective.py were never run by `make test`.
chk "make test collects every python test directory" \
  grep -q 'pytest intelligence/tests analysis tests' Makefile
# SOURCE_REVISION was a hand-kept file, last updated at protocol-0.9 and then
# forgotten, so every manifest produced on the host recorded a tag five protocol
# versions old as the commit that made it. It is derived on every deploy now.
chk "the deployed revision is derived, not committed" \
  bash -c '! git ls-files --error-unmatch SOURCE_REVISION >/dev/null 2>&1'
chk "the deploy records the revision on the host"    grep -q 'recording SOURCE_REVISION' scripts/deploy_to_host.sh
chk "the deploy refuses a tree with no revision"     grep -q 'unverifiable provenance' scripts/deploy_to_host.sh
chk "the generated revision survives rsync --delete" grep -q "protect SOURCE_REVISION" scripts/deploy_to_host.sh

# Protocol 0.5-0.9. Each of these was written after a defect that invalidated a
# run, and each is here because a stale copy of the file would silently undo it.
chk "the objective refuses a missing observable"   grep -q 'no unserved_eligible in observed' analysis/jobs.py
chk "the objective refuses inconsistent accounting" grep -q 'accounting is inconsistent' analysis/jobs.py
chk "the edge reports eligible unserved work"      grep -q '"unserved_eligible": eligible' cmd/csc-node/main.go
chk "eligibility is taken from the event epoch"    grep -q 'q.tick < currentEpoch' cmd/csc-node/main.go
chk "the gateway reports what it accepted"         grep -q '"ingress_accepted":' cmd/csc-node/main.go
chk "every edge reads the frozen budget"           bash -c '! grep -o "\\-sla-ms\", \"[^\"]*\"" docker-compose.nats.yml | sort -u | grep -qv SLA_MS'
chk "the fault is a scenario factor"               grep -q 'DEGRADE_AT' docker-compose.nats.yml
chk "the runner verifies the fault reached the container" grep -q 'ran a different fault than its scenario declares' scripts/m2prime_nats_matrix.sh
chk "the audit bounds served work by the declared severity" grep -q 'declared degradation had no effect' analysis/audit_accounting.py
chk "the budget is looked up per workload level"   test -f configs/budgets.json
chk "features exclude the fault schedule"          grep -q 'FORBIDDEN_SUBSTRINGS' analysis/features.py
chk "a time-only baseline exists"                  grep -q 'TIME_ONLY' analysis/features.py
chk "leakage folds are held out by design point"   grep -q 'held out by DESIGN POINT' analysis/leakage_tests.py
chk "pre-fault needs a strict inequality"          grep -q 'onset > anchor + horizon' analysis/branches.py
chk "no internal reminder in a printing bib note field" bash -c '! grep -E "^[[:space:]]*note[[:space:]]*=" paper/references.bib | grep -qiE "check|todo|fixme|verify|preprint;"'
chk "neighbour selection uses a stable sort"       grep -qF 'kind="stable"' analysis/leakage_tests.py
chk "no live argpartition in the leakage harness"  bash -c '! grep -E "^[^#]*argpartition" analysis/leakage_tests.py'
chk "the per-anchor contrasts have a script"      test -f analysis/action_contrasts.py
chk "that script refuses a factored matrix"       grep -q "is not one thing" analysis/action_contrasts.py
chk "CRC has a portable calibration ledger"       test -f analysis/export_crc_ledger.py
chk "CRC has an implementation-independent replay" test -f analysis/recompute_crc_independent.py
chk "the data package requires the CRC ledger"    grep -q 'crc_calibration.csv' scripts/make_data_package.sh
chk "the data package carries the RCAEval cases"  grep -q 'secondstand/results.jsonl' scripts/make_data_package.sh
chk "the package regenerates its own frozen outputs" bash -c '
  grep -q "Generated inside the data package" scripts/make_data_package.sh &&
  grep -q "disagrees with what the package produces" scripts/make_data_package.sh'
chk "the data package carries the scenario definitions" bash -c '
  grep -q "scenarios.json" scripts/make_data_package.sh &&
  grep -q "scenarios_hash" scripts/make_data_package.sh'
chk "the data package carries every cited analysis" bash -c '
  for f in value_of_protocol.py value_of_protocol_output.txt independent_units.py \
           crc_replay_sensitivity.py units_and_sensitivity_output.txt VALUE_OF_PROTOCOL.md; do
    grep -q "$f" scripts/make_data_package.sh || { echo "$f is not packaged" >&2; exit 1; }
  done'
chk "RCAEval has a standard-library verifier"    test -f secondstand/verify_independent.py
echo
# The manuscript is not part of this repository until the paper is accepted (see
# .gitignore), so these run only where a working copy of it is present. They are
# skipped, not failed, in a clean clone: a check that cannot see its input must
# say so rather than pass or fail.
if [ -f paper/main.tex ]; then
  echo "manuscript invariants"
  chk "transcribed table figures match RESULTS.md"  python3 paper/check_transcribed.py
  # This one needs paper/supplement.aux, which only exists where the supplement
  # has been compiled. On a host with no LaTeX -- the analysis host, for one --
  # the input cannot exist, so failing here would fail the deploy over a file
  # that machine is not supposed to have. A stale aux is a different matter and
  # is caught, because a macro checked against an aux older than the source is
  # not checked at all.
  if [ ! -f paper/supplement.aux ]; then
    echo "  skip  supplement cross-references (supplement not built on this host)"
  elif [ paper/supplement.tex -nt paper/supplement.aux ]; then
    chk "supplement cross-references are current" bash -c '
      echo "supplement.tex is newer than supplement.aux, so the macro check would" >&2
      echo "read section numbering from a stale build. Rebuild the supplement:" >&2
      echo "    cd paper && latexmk -pdf supplement.tex" >&2
      echo "If the content did not actually change, latexmk will decline to run" >&2
      echo "and this will keep failing; force it with latexmk -g -pdf." >&2
      exit 1'
  else
    chk "supplement cross-references are current"   python3 paper/check_supplement_refs.py
  fi
  chk "every citation resolves"                     python3 paper/check_citations.py
  chk "the 12-page version is still archived"       test -f paper/archive/v1-12pages/main.pdf
  chk "no placeholder table in the generated set"  bash -c '! grep -rl "No Experiment Has Been Run" paper/generated_tables 2>/dev/null | grep -q .'
  # The submission folder is a copy and goes stale silently. Uploading a stale
  # copy is the one mistake that cannot be corrected after the fact.
  if [ -d paper/submission-ready ]; then
    chk "the submission folder matches the working copy" bash -c '
      for f in main.tex supplement.tex references.bib table_related.tex table_scenarios.tex table_rcaeval.tex table_replication_sensitivity.tex table_value_of_protocol.tex; do
        cmp -s "paper/$f" "paper/submission-ready/$f" || exit 1
      done'
  fi
  # The archive DOI printed in the paper once pointed at version 0.1 in three
  # documents at once, and the correction was then undone: the cover letter was
  # fixed in paper/submission-ready/, which make_submission_folder.sh wipes and
  # re-copies from submission-ready-keep/. Editing a generated file is not an
  # edit. This greps every document a reader can receive for the superseded
  # version DOI, so the next person to fix the wrong copy is told about it.
  # The DOI a reader is given has been wrong twice now, in different ways: first
  # it was version 0.1, then it was the concept DOI, which is registered and
  # which DataCite calls findable but which did not resolve in a browser. Only
  # one identifier has been opened successfully by a person:
  # 10.5281/zenodo.25151183, version 0.9. Every other zenodo identifier is
  # refused in anything a reader receives, because "registered" is not the test
  # -- "opens" is.
  chk "only the archive DOI that resolves appears in any document" bash -c '
    # A comment or a prose line explaining WHY an identifier is not used is not
    # the identifier being used: this excludes LaTeX comments, shell/YAML
    # comments and the Markdown lines that document the decision, and keeps
    # everything a reader is actually handed.
    hits=$(grep -rnE "zenodo\.(23165224|23165225|23169891|23317517|23321904|23814311|23814731|23820907|23835333|24988307)" \
             paper/main.tex paper/supplement.tex \
             paper/submission-ready-keep paper/submission-ready \
             README.md CITATION.cff 2>/dev/null \
           | grep -vE ":[[:space:]]*[%#]" \
           | grep -vE "is registered|did not resolve|superseded|not used" || true)
    if [ -n "$hits" ]; then
      echo "these name an archive DOI that is not the one known to resolve" >&2
      echo "(10.5281/zenodo.25151183, version 0.9):" >&2
      echo "$hits" >&2
      echo "the cover letter source is paper/submission-ready-keep/cover_letter.md," >&2
      echo "not the generated copy under paper/submission-ready/." >&2
      exit 1
    fi'
  # The UNCONFIRMED macro and its two guards are gone: every author fact they
  # stood in for -- affiliations, e-mail addresses, contributions, the spelling
  # of a name, four sets of research interests -- was supplied by the people
  # named, on 2026-10-16. A guard with nothing left to guard is noise in a
  # summary that must stay readable, and this one did its job: the paper could
  # not be built, let alone submitted, while a line about a person was fiction.
  # If a gap ever reopens, the macro is three lines and the check is two.
  # Grepping the LaTeX log does not catch this: a \cite in a document with no
  # bibliography at all raises no warning, it just typesets [?]. Read the PDF.
  if command -v pdftotext >/dev/null 2>&1; then
    # Every check below reads a built PDF. make_submission_folder.sh writes the
    # PDFs into paper/submission-ready/ and does NOT refresh the stale copies that
    # used to sit in paper/, so these checks spent hours validating a document five
    # hours older than the sources -- passing on an author line and a title that
    # had already been replaced. Refuse before reading a PDF older than its source.
    chk "the built PDFs are newer than their sources" bash -c '
      for pdf in paper/submission-ready/main.pdf paper/submission-ready/supplement.pdf; do
        [ -f "$pdf" ] || { echo "$pdf is missing; run make_submission_folder.sh" >&2; exit 1; }
        for src in paper/main.tex paper/supplement.tex paper/references.bib \
                   paper/table_rcaeval.tex paper/table_replication_sensitivity.tex \
                   paper/table_value_of_protocol.tex; do
          [ -f "$src" ] || continue
          [ "$pdf" -nt "$src" ] || {
            echo "$pdf is older than $src; rebuild before auditing" >&2; exit 1; }
        done
      done'
    chk "no unresolved citation in the manuscript PDF"  bash -c '! pdftotext paper/submission-ready/main.pdf - 2>/dev/null | grep -q "\[?\]"'
    chk "no unconfirmed authorship placeholder in the PDF" bash -c '! pdftotext paper/submission-ready/main.pdf - 2>/dev/null | grep -q "UNCONFIRMED"'
    chk "no unresolved citation in the supplement PDF"  bash -c '! pdftotext paper/submission-ready/supplement.pdf - 2>/dev/null | grep -q "\[?\]"'
    # A control word swallows the space after it, so "\SupImpl gives" typesets as
    # "S4gives". Four of these reached a PDF that compiled without a warning.
    # A trailing % after a sentence swallows the line break, and LaTeX then drops
    # the next line's leading space: "[5].We make". It compiles, raises nothing,
    # and looks like a missed final proofread to an editor. Caught by a reviewer,
    # not by us.
    # The supplement went out under two authors while the manuscript had four.
    # Nothing links the two author lines, so they drift silently and a reviewer
    # reads it as a package nobody assembled. Compare the rendered pages.
    chk "manuscript and supplement name the same authors" bash -c '
      m=$(pdfpage paper/submission-ready/main.pdf 1 1 | grep -c "Zinko")
      s=$(pdfpage paper/submission-ready/supplement.pdf 1 1 | grep -c "Zinko")
      [ "$m" -ge 1 ] && [ "$s" -ge 1 ]'
    # The cover letter carried the manuscript's PREVIOUS title through a retarget
    # and a full rewrite of the contribution. Nobody reads a letter's subject line
    # twice. Compare it against the title the PDF actually prints.
    # A version number in prose is not an identifier, so the DOI guard never saw
    # it: "Version 0.5 of the archive" sat in the availability paragraph through
    # two renames while the DOI beside it was current, and a full REPO AUDIT OK
    # was reported over it twice. Read the version out of the BUILT PDFs, which
    # is what a reader is handed, and require every mention to be the one
    # CITATION.cff declares.
    chk "every archive version printed in the PDFs is the current one" bash -c '
      want=$(sed -n '"'"'s/^version: *"\([0-9.]*\)"/\1/p'"'"' CITATION.cff)
      [ -n "$want" ] || { echo "CITATION.cff states no version" >&2; exit 1; }
      bad=0
      for pdf in paper/submission-ready/main.pdf paper/submission-ready/supplement.pdf; do
        txt=$(pdfpage "$pdf" 1 40) || { echo "could not read $pdf" >&2; exit 1; }
        for v in $(printf "%s" "$txt" | grep -oE "[Vv]ersion[ ~]+[0-9]+\.[0-9]+" |
                     grep -oE "[0-9]+\.[0-9]+" | sort -u); do
          [ "$v" = "$want" ] || { echo "$pdf prints version $v, CITATION.cff says $want" >&2; bad=1; }
        done
      done
      [ "$bad" = 0 ]'
    chk "the cover letter names the manuscript's current title" bash -c '
      t=$(pdfpage paper/submission-ready/main.pdf 1 1 |
            tr "\n" " " | tr -s " " |
            grep -o "Comparisons Below the Noise[^.]*Diagnosis" | head -1)
      [ -n "$t" ] || { echo "could not read the title from main.pdf" >&2; exit 1; }
      for f in paper/submission-ready-keep/cover_letter.md \
               paper/submission-ready/cover_letter.md; do
        [ -f "$f" ] || continue
        tr "\n" " " <"$f" | tr -s " " | grep -qF "$t" || {
          echo "$f does not carry: $t" >&2; exit 1; }
      done'
    # The supplement described the archive as unpublished for as long as the main
    # paper described it as published. Prose without an identifier in it is exactly
    # what a DOI rename misses, so look for the claim rather than the number.
    chk "no document still calls the archive unpublished" bash -c '
      ! grep -rniE "contains only the source snapshot|blocked from submission until|package (has been|is being) prepared" \
          paper/main.tex paper/supplement.tex \
          paper/submission-ready-keep paper/submission-ready 2>/dev/null \
        | grep -vE ":[[:space:]]*%"'
    chk "no sentence glued to the next one after a citation" bash -c '
      ! pdftotext paper/submission-ready/main.pdf - 2>/dev/null | grep -qE "\]\.[A-Z]" '
    chk "no cross-reference glued to the next word"     bash -c '! pdftotext paper/submission-ready/main.pdf - 2>/dev/null | grep -qE "S[0-9]+(-[A-Z])?[a-z]"'
  else
    echo "  skip  unresolved-citation check (pdftotext not installed)"
  fi
else
  echo "manuscript invariants: skipped (no working copy of the manuscript here)"
fi
# The RCAEval method filter was corrected after epsilon-Diagnosis omitted the
# true service from 352/375 rankings. A frozen output file still carried the
# withdrawn three-method counts even after code and prose had changed. Re-run
# the generator and compare its complete stdout, so the archive cannot contain
# a stale but plausible-looking analysis.
chk "frozen RCAEval analysis matches its generator" bash -c '
  generated=$(mktemp)
  frozen=$(mktemp)
  trap "rm -f \"$generated\" \"$frozen\"" EXIT
  python3 secondstand/analyse2.py | sed "s/[[:space:]]*$//" >"$generated" &&
    sed "s/[[:space:]]*$//" secondstand/analysis_output.txt >"$frozen" &&
    diff -u "$frozen" "$generated"'
# Submission blockers. These are not regressions, so they do not fail the audit;
# they are things that must be true before the manuscript is submitted and are
# printed every run so that none of them is submitted by being forgotten.
echo
if [ ! -f paper/main.tex ]; then
  echo "submission blockers: skipped (no working copy of the manuscript here)"
else
echo "submission blockers"
blockers=0
n=$(grep -c '^- \[ \]' PRESUBMISSION.md || true)
if [ "$n" -gt 0 ]; then
  printf '  TODO  %s open gate(s) in PRESUBMISSION.md\n' "$n"
  grep -n '^- \[ \] ' PRESUBMISSION.md | sed 's/^/        /' | cut -c1-110
  blockers=$((blockers+1))
fi
if [ -f paper/generated_tables/table_prediction.as-reported ]; then
  printf '  TODO  regenerate table_prediction.tex on the analysis host under the\n'
  printf '        stable-sort fix, then delete table_prediction.as-reported (protocol 0.28)\n'
  blockers=$((blockers+1))
fi
# the canonical prediction table is the one both hosts agree on; 0.1174 was the
# pre-fix time-only control and must not come back through a stale copy
if grep -q '0\.1174' paper/main.tex paper/generated_tables/table_prediction.tex 2>/dev/null; then
  printf '  TODO  the pre-fix time-only control 0.1174 is back in the manuscript\n'
  blockers=$((blockers+1))
fi
if grep -q 'peer-reviewed version' paper/references.bib; then
  printf '  TODO  references.bib still flags preprints to re-check before submission\n'
  blockers=$((blockers+1))
fi
if [ "$blockers" -eq 0 ]; then echo "  none"; fi
fi

# The register is the source of the manuscript's statement about
# reproducibility. A register whose own flags contradict each other -- a level-A
# result that also needs the analysis host, a level-C result described as
# publicly reproducible -- would put a claim in the paper that a reviewer can
# falsify in an afternoon. The schema check is cheap, so it runs every time.
chk "data-availability register is self-consistent" \
  python3 -I scripts/audit_data_availability.py --schema-only

echo
if [ "$fail" -eq 0 ]; then
  echo "REPO AUDIT OK"
else
  echo "REPO AUDIT FAILED -- ${#failed_checks[@]} check(s):"
  for d in "${failed_checks[@]}"; do printf '  - %s\n' "$d"; done
  echo "Usually a fixed file has been overwritten by an older copy. The names"
  echo "above say which, so the last few lines of output are enough to act on."
fi
exit $fail
