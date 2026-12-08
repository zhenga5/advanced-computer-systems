#!/usr/bin/env python3
"""Run every workload x policy x seed at the base config, then sweep one parameter at a time.
Every policy in a comparison gets the same trace and the same initial placement.

Run from track-b-page-migration/:
    python scripts/run_experiments.py                 # full run, writes results/results.csv
    python scripts/run_experiments.py --quick         # small smoke test
"""
import argparse, csv, json, sys, time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pagemig.sim import Config, simulate          # noqa: E402
from pagemig.policies import make_policy          # noqa: E402
from pagemig.trace import make_trace, BLOCK_BYTES # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs/default.json"))
    ap.add_argument("--out", default=str(ROOT / "results/results.csv"))
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    c = json.load(open(a.config))
    if a.quick:
        c["n_accesses"], c["seeds"] = 100000, [0]
        a.out = str(ROOT / "results/quick.csv")

    base = Config(**c["base"])
    runs = [("base", "", base)]
    for param, values in c["sweeps"].items():
        runs += [(param, v, replace(base, **{param: v})) for v in values]

    n_blocks = base.working_set_bytes // BLOCK_BYTES   # working set is fixed in bytes
    rows, t0 = [], time.time()
    for seed in c["seeds"]:
        for w in c["workloads"]:
            blocks = make_trace(w, n_blocks, c["n_accesses"], seed=seed)
            for sweep, value, cfg in runs:
                for pol in c["policies"]:
                    r = simulate(blocks, cfg, make_policy(pol), seed=seed)
                    r.update(workload=w, seed=seed, sweep=sweep, sweep_value=value)
                    rows.append(r)
            print(f"seed {seed} {w:8s} done  ({time.time() - t0:5.1f}s)", flush=True)

    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader(); wr.writerows(rows)
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
