"""Migration policies.

Every `decision_interval` accesses the simulator calls policy.decide(). The policy sees
`counts[p]`: how many times page p was accessed in the last `observation_window` accesses,
and `in_fast[p]`: whether page p is currently in fast memory.
It returns a list of swaps (promote_page, demote_page). A swap moves one remote page into
fast memory and one fast page out, so fast memory never goes over capacity.
"""
import numpy as np


class Static:
    """Baseline: pages stay where they started."""
    name = "static"

    def decide(self, counts, in_fast, sim):
        return []


def _candidates(counts, in_fast, k):
    """Up to k (hot remote page, cold fast page) pairs: the hottest remote pages
    paired with the coldest fast pages, hottest-with-coldest first."""
    remote = np.flatnonzero(~in_fast)
    fast = np.flatnonzero(in_fast)
    if remote.size == 0 or fast.size == 0:
        return []
    k = min(k, remote.size, fast.size)
    hot = remote[np.argsort(-counts[remote], kind="stable")[:k]]
    cold = fast[np.argsort(counts[fast], kind="stable")[:k]]
    return list(zip(hot.tolist(), cold.tolist()))


class AccessCount:
    """Swap a remote page with a fast page whenever the remote page was accessed
    more often in the observation window. Ignores the cost of moving pages."""
    name = "access_count"

    def __init__(self, max_swaps=8):
        self.max_swaps = max_swaps

    def decide(self, counts, in_fast, sim):
        return [(h, c) for h, c in _candidates(counts, in_fast, self.max_swaps)
                if counts[h] > counts[c]]


class CostAware:
    """Swap only when the expected time saved is larger than the time the swap costs.

    Prediction: assume each page keeps the access rate it had in the observation window
    for the next `horizon` accesses:  future(p) = counts[p] * horizon / window.
    Promoting hot page h saves (remote_ns - local_ns) on each of its future accesses.
    Demoting cold page c costs  (remote_ns - local_ns) on each of its future accesses.
        benefit = (future(h) - future(c)) * (remote_ns - local_ns)
    Swap if benefit > swap_ns (the time to move both pages).
    """
    name = "cost_aware"

    def __init__(self, max_swaps=8, horizon=None):
        self.max_swaps = max_swaps
        self.horizon = horizon      # None -> use the observation window length

    def decide(self, counts, in_fast, sim):
        cfg = sim.cfg
        horizon = self.horizon or cfg.observation_window
        scale = horizon / cfg.observation_window
        gap = cfg.remote_ns - cfg.local_ns
        out = []
        for h, c in _candidates(counts, in_fast, self.max_swaps):
            benefit = (counts[h] - counts[c]) * scale * gap
            if benefit > cfg.swap_ns:
                out.append((h, c))
        return out


class Oracle:
    """Reference point, not a realizable policy. Uses the same rule as CostAware, but with
    the *actual* number of accesses each page will receive in the next `horizon` accesses
    instead of a prediction from the past. It shows how much of cost-aware's gap is caused
    by imperfect prediction. (It is not a proven optimum: it still decides greedily, one
    interval at a time, with the same 8-swap limit.)"""
    name = "oracle"
    needs_future = True

    def __init__(self, max_swaps=8):
        self.max_swaps = max_swaps

    def decide(self, counts, in_fast, sim):
        cfg = sim.cfg
        future = sim.future_counts(cfg.observation_window)
        gap = cfg.remote_ns - cfg.local_ns
        out = []
        for h, c in _candidates(future, in_fast, self.max_swaps):
            if (future[h] - future[c]) * gap > cfg.swap_ns:
                out.append((h, c))
        return out


POLICIES = {"static": Static, "access_count": AccessCount, "cost_aware": CostAware,
            "oracle": Oracle}


def make_policy(name, **kw):
    return POLICIES[name](**kw)
