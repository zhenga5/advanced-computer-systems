#!/usr/bin/env python3
"""Make the report figures from results/results.csv. Values are averaged over seeds.

Run from track-b-page-migration/:   python scripts/make_plots.py
"""
import csv, sys
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POLICIES = ["static", "access_count", "cost_aware", "oracle"]
LABEL = {"static": "Static", "access_count": "Access-count", "cost_aware": "Cost-aware",
         "oracle": "Oracle (reference)"}
COLOR = {"static": "#257de0", "access_count": "#f47230", "cost_aware": "#00b894",
         "oracle": "#f2a600"}
MARKER = {"static": "o", "access_count": "s", "cost_aware": "^", "oracle": "D"}
STYLE = {"oracle": "--"}
WL = {"stable": "Stable locality", "shifting": "Shifting locality"}

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
                     "axes.axisbelow": True, "legend.frameon": False})


def load(path):
    rows = list(csv.DictReader(open(path)))
    agg = defaultdict(list)
    for r in rows:
        agg[(r["workload"], r["sweep"], r["sweep_value"], r["policy"])].append(r)
    return agg


def mean(agg, key, metric):
    return float(np.mean([float(r[metric]) for r in agg[key]]))


def base_bars(agg, out):
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    x = np.arange(2); w = 0.2
    for i, p in enumerate(POLICIES):
        vals = [mean(agg, (wl, "base", "", p), "total_ns") / 1e6 for wl in WL]
        bars = ax.bar(x + (i - 1.5) * w, vals, w - 0.02, color=COLOR[p], label=LABEL[p])
        ax.bar_label(bars, fmt="%.0f", padding=2, fontsize=9)
    ax.set_xticks(x, list(WL.values()))
    ax.set_ylabel("Simulated time (ms), 1M accesses")
    ax.set_title("Base configuration: fast memory = 25% of working set", loc="left")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    fig.tight_layout(); fig.savefig(out / "base_runtime.png", dpi=160); plt.close(fig)


def sweep(agg, out, param, workload, xlabel, fname, xfmt=None, logx=False, second=None):
    vals = sorted({k[2] for k in agg if k[1] == param}, key=float)
    xs = [float(v) for v in vals]
    xplot = [xfmt(v) for v in xs] if xfmt else xs
    panels = [("total_ns", "Simulated time (ms)", 1e6)] + ([second] if second else [])
    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 3.4), squeeze=False)
    for ax, (metric, ylabel, div) in zip(axes[0], panels):
        for p in POLICIES:
            ys = [mean(agg, (workload, param, v, p), metric) / div for v in vals]
            ax.plot(xplot, ys, color=COLOR[p], marker=MARKER[p], ms=7, lw=2, label=LABEL[p],
                    ls=STYLE.get(p, "-"))
        if logx: ax.set_xscale("log", base=2)
        ax.set_xticks(xplot, [f"{v:g}" for v in xplot])
        ax.minorticks_off()
        ax.set_xlabel(xlabel); ax.set_ylabel(ylabel)
    axes[0][0].legend()
    fig.suptitle(f"{WL[workload]} workload", x=0.02, ha="left")
    fig.tight_layout(); fig.savefig(out / fname, dpi=160); plt.close(fig)


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/results.csv"
    out = ROOT / "plots"; out.mkdir(exist_ok=True)
    agg = load(src)
    base_bars(agg, out)
    local = ("local_frac", "Fraction of accesses to fast memory", 1)
    migf = ("mig_time_frac", "Fraction of time spent migrating", 1)
    sweep(agg, out, "mig_bw_gbps", "shifting", "Migration copy bandwidth (GB/s)",
          "sweep_migration_bw.png", logx=True, second=local)
    sweep(agg, out, "page_bytes", "shifting", "Page size (KiB)", "sweep_page_size.png",
          xfmt=lambda b: b / 1024, logx=True, second=migf)
    sweep(agg, out, "fast_bytes", "stable", "Fast memory (% of 64 MiB working set)",
          "sweep_fast_capacity.png", xfmt=lambda b: 100 * b / 2**26, logx=True, second=local)
    sweep(agg, out, "remote_ns", "stable", "Remote memory latency (ns)", "sweep_remote_latency.png")
    swaps = ("swaps", "Swaps per run", 1)
    sweep(agg, out, "observation_window", "shifting", "Observation window (accesses)",
          "sweep_observation_window.png", logx=True, second=swaps)
    sweep(agg, out, "decision_interval", "shifting", "Decision interval (accesses)",
          "sweep_decision_interval.png", logx=True, second=swaps)
    print("plots written to", out)


if __name__ == "__main__":
    main()
