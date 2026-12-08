"""Two-tier memory simulator, one access at a time.

Timing model (all parameters are assumptions, not measurements):
  * An access to a page in fast memory costs local_ns. Otherwise it costs remote_ns.
  * Every decision_interval accesses, after the current access, the policy may request swaps.
  * Migration is blocking: the time for all requested swaps is added to the latency of the
    access that triggered the decision. Nothing else runs during a migration.
  * Moving one page costs  mig_fixed_ns + page_bytes / mig_bw  (fixed part: page-table update,
    TLB shootdown, etc.; the rest: copying). A swap moves two pages, so
    swap_ns = 2 * page_move_ns, and traffic per swap = 2 * page_bytes.
  * Per-access latency = access cost + any migration stall charged to that access.
    p50/p95/p99 are computed over these per-access latencies.
  * total_ns = sum of per-access latencies (access time + migration time).
"""
from dataclasses import dataclass, asdict, field
import numpy as np

from .trace import BLOCK_BYTES


@dataclass
class Config:
    working_set_bytes: int = 64 * 2**20      # 64 MiB touched by the workload
    fast_bytes: int = 16 * 2**20             # 16 MiB of fast memory (25% of working set)
    page_bytes: int = 4096
    local_ns: float = 100.0
    remote_ns: float = 250.0
    mig_fixed_ns: float = 1000.0             # per page moved
    mig_bw_gbps: float = 10.0                # GB/s for copying (1 GB/s = 1 byte/ns)
    observation_window: int = 10000          # accesses counted when deciding
    decision_interval: int = 1000            # accesses between decisions
    swap_ns_override: float | None = None    # tests can set the swap cost directly

    @property
    def n_pages(self):
        return self.working_set_bytes // self.page_bytes

    @property
    def fast_pages(self):
        return self.fast_bytes // self.page_bytes

    @property
    def page_move_ns(self):
        return self.mig_fixed_ns + self.page_bytes / self.mig_bw_gbps

    @property
    def swap_ns(self):
        if self.swap_ns_override is not None:
            return self.swap_ns_override
        return 2 * self.page_move_ns


class Simulator:
    def __init__(self, cfg: Config, policy, initial_fast):
        self.cfg = cfg
        self.policy = policy
        self.in_fast = np.zeros(cfg.n_pages, dtype=bool)
        self.in_fast[np.asarray(initial_fast, dtype=np.int64)] = True
        assert self.in_fast.sum() <= cfg.fast_pages, "initial placement exceeds fast capacity"

    def future_counts(self, horizon):
        """Accesses per page in the next `horizon` accesses (used only by the oracle)."""
        nxt = self._pages[self.i + 1 : self.i + 1 + horizon]
        return np.bincount(nxt, minlength=self.cfg.n_pages)

    def run(self, pages):
        cfg = self.cfg
        self._pages = pages
        n = len(pages)
        lat = np.empty(n)
        counts = np.zeros(cfg.n_pages, dtype=np.int64)
        in_fast = self.in_fast
        swaps = 0
        mig_ns = 0.0
        local_hits = 0
        W, D = cfg.observation_window, cfg.decision_interval
        for i in range(n):
            p = pages[i]
            if in_fast[p]:
                t = cfg.local_ns
                local_hits += 1
            else:
                t = cfg.remote_ns
            counts[p] += 1
            if i >= W:                       # slide the observation window
                counts[pages[i - W]] -= 1
            if (i + 1) % D == 0:
                self.i = i                    # lets scripted test policies know the time
                for h, c in self.policy.decide(counts, in_fast, self):
                    assert not in_fast[h] and in_fast[c], "bad swap"
                    in_fast[h], in_fast[c] = True, False
                    swaps += 1
                    t += cfg.swap_ns          # blocking: this access waits for the copy
                    mig_ns += cfg.swap_ns
            lat[i] = t
        assert in_fast.sum() <= cfg.fast_pages, "fast capacity exceeded"
        total = float(lat.sum())
        return {
            "accesses": n,
            "total_ns": total,
            "throughput_macc_per_s": n / total * 1e3,   # million accesses per second
            "local_frac": local_hits / n,
            "remote_frac": 1 - local_hits / n,
            "swaps": swaps,
            "pages_moved": 2 * swaps,
            "mig_bytes": 2 * swaps * cfg.page_bytes,
            "mig_ns": mig_ns,
            "mig_time_frac": mig_ns / total,
            "mean_ns": float(lat.mean()),
            "p50_ns": float(np.percentile(lat, 50)),
            "p95_ns": float(np.percentile(lat, 95)),
            "p99_ns": float(np.percentile(lat, 99)),
            "p999_ns": float(np.percentile(lat, 99.9)),
            "max_ns": float(lat.max()),
        }


def blocks_to_pages(blocks, page_bytes):
    return blocks // (page_bytes // BLOCK_BYTES)


def random_initial_fast(cfg, seed):
    """Seeded random initial placement: fill fast memory with randomly chosen pages.
    Every policy gets the same placement for the same (config, seed)."""
    rng = np.random.default_rng(10_000 + seed)
    return rng.choice(cfg.n_pages, size=cfg.fast_pages, replace=False)


def simulate(blocks, cfg, policy, seed=0, initial_fast=None):
    pages = blocks_to_pages(blocks, cfg.page_bytes)
    if initial_fast is None:
        initial_fast = random_initial_fast(cfg, seed)
    r = Simulator(cfg, policy, initial_fast).run(pages)
    return {"policy": policy.name, **asdict(cfg), "swap_ns": cfg.swap_ns, **r}
