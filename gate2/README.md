# Gate 2 — PostgreSQL HA pilot

- `GATE2_PILOT_PROTOCOL.md` — questions, design, abort rule, outcomes, analysis and the decision table (draft until frozen).
- `pilot/` — the stack (`docker-compose.yml`, `patroni/`, `haproxy/`, `client/`), `design.json`, `run_pilot.py`, `lab_guard.sh`.
- `SMOKE_TEST.md` — the sandbox plumbing check (not data).

On the lab VM:

```bash
sudo touch /etc/csc-lab-vm            # only on the lab VM
cd gate2/pilot
bash lab_guard.sh
python3 run_pilot.py --dry-run
python3 run_pilot.py --check
docker compose -p pgpilot build
# freeze: set "frozen": true in design.json, commit with the protocol hash, then
python3 run_pilot.py --arm verified --out results
python3 run_pilot.py --arm reset    --out results
python3 -I ../../analysis/independent_reference.py results/verified --k-eval 3 --k-ref 3 --cluster design-point --out-dir results/analysis --tag verified-dp
python3 -I ../../analysis/independent_reference.py results/reset    --k-eval 3 --k-ref 3 --cluster design-point --out-dir results/analysis --tag reset-dp
```

The runner is resumable: it appends to `results/<arm>/jobs.csv` and skips branches already recorded.
