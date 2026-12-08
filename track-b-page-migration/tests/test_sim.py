"""Correctness checks with answers small enough to work out by hand.
Run from track-b-page-migration/:   python -m pytest -q
"""
import sys
from pathlib import Path
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pagemig.sim import Config, Simulator, simulate, random_initial_fast
from pagemig.policies import Static, AccessCount, CostAware
from pagemig.trace import make_trace

A, B = 0, 1


class Scripted:
    """Test-only policy: perform given swaps after given access indexes."""
    name = "scripted"

    def __init__(self, plan):
        self.plan = plan            # {access_index: [(promote, demote), ...]}

    def decide(self, counts, in_fast, sim):
        return self.plan.get(sim.i, [])


def tiny_cfg(**kw):
    # Two 4 KiB pages, room for one in fast memory, swap cost fixed at 3000 ns.
    base = dict(working_set_bytes=2 * 4096, fast_bytes=4096, page_bytes=4096,
                local_ns=100, remote_ns=250, swap_ns_override=3000,
                observation_window=4, decision_interval=1)
    base.update(kw)
    return Config(**base)


def run_tiny(policy, trace=(B, B, B, B), **kw):
    return Simulator(tiny_cfg(**kw), policy, initial_fast=[A]).run(np.array(trace))


def test_static_hand_example():
    r = run_tiny(Static())
    assert r["total_ns"] == 4 * 250 == 1000
    assert r["swaps"] == 0 and r["mig_bytes"] == 0


def test_forced_swap_hand_example():
    # Swap right after the first access: 250 + 3000 (stall) + 100 + 100 + 100.
    r = run_tiny(Scripted({0: [(B, A)]}))
    assert r["total_ns"] == 3550
    assert r["swaps"] == 1 and r["pages_moved"] == 2 and r["mig_bytes"] == 2 * 4096
    assert r["mig_ns"] == 3000
    assert r["local_frac"] == 0.75
    assert r["max_ns"] == 3250          # the stalled access: 250 + 3000


def test_more_local_accesses_can_still_be_slower():
    # The swap raises the local fraction from 0% to 75% but takes longer overall.
    s, f = run_tiny(Static()), run_tiny(Scripted({0: [(B, A)]}))
    assert f["local_frac"] > s["local_frac"] and f["total_ns"] > s["total_ns"]


def test_access_count_swaps_even_when_it_does_not_pay():
    r = run_tiny(AccessCount())
    assert r["swaps"] == 1 and r["total_ns"] == 3550


def test_cost_aware_refuses_unprofitable_swap():
    # Window of 4: after one access, B's predicted future is 1 access -> saves 150 ns < 3000 ns.
    r = run_tiny(CostAware())
    assert r["swaps"] == 0 and r["total_ns"] == 1000


def test_cost_aware_swaps_when_it_pays():
    # Window of 40 accesses to B: predicted saving 40 * 150 = 6000 ns > 3000 ns.
    trace = [B] * 100
    r = run_tiny(CostAware(), trace=trace, observation_window=40)
    s = run_tiny(Static(), trace=trace, observation_window=40)
    assert r["swaps"] == 1 and r["total_ns"] < s["total_ns"]


@pytest.mark.parametrize("policy", [Static(), AccessCount(), CostAware()])
@pytest.mark.parametrize("workload", ["stable", "shifting"])
def test_invariants_on_real_traces(policy, workload):
    cfg = Config(working_set_bytes=4 * 2**20, fast_bytes=2**20,
                 observation_window=2000, decision_interval=500)
    blocks = make_trace(workload, cfg.working_set_bytes // 4096, 20000, seed=3)
    init = random_initial_fast(cfg, 3)
    sim = Simulator(cfg, policy, init)
    r = sim.run(blocks)
    # Fast memory is full and within capacity; each page is in exactly one tier (boolean flag).
    assert sim.in_fast.sum() == cfg.fast_pages
    # Time is conserved: access time + migration time = total.
    n_local = round(r["local_frac"] * r["accesses"])
    access_ns = n_local * cfg.local_ns + (r["accesses"] - n_local) * cfg.remote_ns
    assert r["total_ns"] == pytest.approx(access_ns + r["mig_ns"])
    assert r["mig_ns"] == pytest.approx(r["swaps"] * cfg.swap_ns)
    assert r["mig_bytes"] == 2 * r["swaps"] * cfg.page_bytes


def test_same_trace_and_placement_for_every_policy():
    cfg = Config(working_set_bytes=4 * 2**20, fast_bytes=2**20)
    assert np.array_equal(random_initial_fast(cfg, 5), random_initial_fast(cfg, 5))
    t1 = make_trace("shifting", 1024, 5000, seed=5)
    t2 = make_trace("shifting", 1024, 5000, seed=5)
    assert np.array_equal(t1, t2)


# ---------------------------------------------------------------------------
# Checks against theory: large runs should match numbers computed without the simulator.

from pagemig.trace import _zipf_probs
from pagemig.policies import Oracle
from pagemig.sim import blocks_to_pages


def test_uniform_static_matches_capacity_fraction():
    # Uniform traffic: every page is equally likely, so static placement should serve
    # fast_bytes / working_set_bytes = 25% of accesses from fast memory.
    cfg = Config(working_set_bytes=16 * 2**20, fast_bytes=4 * 2**20)
    blocks = make_trace("uniform", cfg.working_set_bytes // 4096, 200_000, seed=7)
    r = simulate(blocks, cfg, Static(), seed=7)
    assert r["local_frac"] == pytest.approx(0.25, abs=0.005)
    # And the total time follows directly: 0.25 * 100 + 0.75 * 250 = 212.5 ns per access.
    assert r["mean_ns"] == pytest.approx(212.5, abs=1.0)


@pytest.mark.parametrize("page_bytes", [4096, 65536])
def test_stable_static_matches_zipf_popularity(page_bytes):
    # Stable Zipf trace: the expected fast-memory fraction for static placement is the summed
    # popularity of every block whose page starts in fast memory. Compute it from the Zipf
    # formula and compare with the simulator.
    cfg = Config(working_set_bytes=8 * 2**20, fast_bytes=2 * 2**20, page_bytes=page_bytes)
    n_blocks, seed = cfg.working_set_bytes // 4096, 11
    blocks = make_trace("stable", n_blocks, 300_000, seed=seed)
    order = np.random.default_rng(seed).permutation(n_blocks)   # same as trace.stable()
    p_block = np.empty(n_blocks)
    p_block[order] = _zipf_probs(n_blocks, 1.0)                  # popularity of each block
    fast = np.zeros(cfg.n_pages, dtype=bool)
    fast[random_initial_fast(cfg, seed)] = True
    expected = p_block[fast[blocks_to_pages(np.arange(n_blocks), page_bytes)]].sum()
    r = simulate(blocks, cfg, Static(), seed=seed)
    assert r["local_frac"] == pytest.approx(expected, abs=0.01)


def test_cost_aware_never_migrates_on_uniform():
    # With no locality, no page is predictably hotter than another, so the predicted benefit
    # rarely beats the swap cost. Access-count still swaps and ends up slower than static.
    cfg = Config(working_set_bytes=16 * 2**20, fast_bytes=4 * 2**20)
    blocks = make_trace("uniform", cfg.working_set_bytes // 4096, 200_000, seed=2)
    s = simulate(blocks, cfg, Static(), seed=2)
    c = simulate(blocks, cfg, CostAware(), seed=2)
    a = simulate(blocks, cfg, AccessCount(), seed=2)
    assert c["swaps"] == 0 and c["total_ns"] == s["total_ns"]
    assert a["swaps"] > 0 and a["total_ns"] > s["total_ns"]


# ---------------------------------------------------------------------------
# Oracle and decision-interval checks.

def test_oracle_hand_examples():
    # B, B, B, B with a 3000 ns swap: B has only 3 future accesses (saves 450 ns), so the
    # oracle refuses, like cost-aware.
    assert run_tiny(Oracle())["total_ns"] == 1000
    # 100 accesses to B, window 40: the oracle sees 40 future accesses (saves 6000 ns) and
    # swaps right after the first access: 250 + 3000 + 99 * 100 = 13150 ns.
    r = run_tiny(Oracle(), trace=[B] * 100, observation_window=40)
    assert r["swaps"] == 1 and r["total_ns"] == 13150
    # Cost-aware must wait until B's past count is high enough, so it cannot do better.
    c = run_tiny(CostAware(), trace=[B] * 100, observation_window=40)
    assert c["total_ns"] >= r["total_ns"]


def test_oracle_future_counts_are_exact():
    # The oracle's view of the future must match the trace exactly.
    cfg = Config(working_set_bytes=2**20, fast_bytes=2**18)
    pages = make_trace("shifting", cfg.n_pages, 5000, seed=4)
    sim = Simulator(cfg, Static(), random_initial_fast(cfg, 4))
    sim._pages, sim.i = pages, 999
    assert np.array_equal(sim.future_counts(500),
                          np.bincount(pages[1000:1500], minlength=cfg.n_pages))


@pytest.mark.parametrize("interval", [250, 1000, 4000])
def test_swaps_bounded_by_decisions(interval):
    # A policy can only act at decision points, at most max_swaps (8) times each.
    cfg = Config(working_set_bytes=4 * 2**20, fast_bytes=2**20,
                 observation_window=2000, decision_interval=interval)
    blocks = make_trace("shifting", cfg.working_set_bytes // 4096, 40_000, seed=1)
    r = simulate(blocks, cfg, AccessCount(), seed=1)
    assert r["swaps"] <= 8 * (40_000 // interval)
