#!/usr/bin/env python3
"""Acknowledged-write workload. One INSERT per tick through HAProxy; every
acknowledgement and every failure is logged with a monotonic and a wall time.
The ack log is the ground for the integrity outcome: an acknowledged client_seq
missing from the surviving primary is a lost acknowledged write.

    python3 /writer.py --rate 20 --seconds 90 --out /out/acks.jsonl --start-seq N
"""
import argparse, json, time
import psycopg

ap = argparse.ArgumentParser()
ap.add_argument("--dsn", default="host=haproxy port=5000 user=postgres dbname=postgres connect_timeout=1")
ap.add_argument("--rate", type=float, required=True)
ap.add_argument("--seconds", type=float, required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--start-seq", type=int, default=1)
a = ap.parse_args()
period = 1.0 / a.rate
conn = None
seq = a.start_seq
t0 = time.monotonic()
with open(a.out, "a", buffering=1) as log:
    next_t = t0
    while time.monotonic() - t0 < a.seconds:
        now = time.monotonic()
        if now < next_t:
            time.sleep(next_t - now)
        next_t += period
        rec = {"seq": seq, "t": time.monotonic() - t0, "wall": time.time()}
        try:
            if conn is None or conn.closed:
                conn = psycopg.connect(a.dsn, autocommit=True)
                conn.execute("SET statement_timeout = 2000")
            conn.execute("INSERT INTO pilot_writes(client_seq) VALUES (%s)", (seq,))
            rec["ok"] = 1
        except Exception as e:  # any failure is an unacknowledged write
            rec["ok"] = 0; rec["err"] = type(e).__name__
            try:
                conn and conn.close()
            except Exception:
                pass
            conn = None
        rec["t_ack"] = time.monotonic() - t0
        log.write(json.dumps(rec) + "\n")
        seq += 1
