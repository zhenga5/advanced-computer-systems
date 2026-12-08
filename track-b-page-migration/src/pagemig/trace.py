"""Synthetic memory-access traces.

A trace is a numpy array of *block* ids. A block is 4 KiB, the smallest page size we test.
The simulator maps blocks to pages with  page = block // (page_bytes // 4096),
so every page size sees exactly the same access stream.

Assumptions (state these in the report):
  * Popularity follows a Zipf distribution: a few blocks get most accesses.
  * Popular blocks are scattered randomly across the address space (no spatial locality).
    This is the worst case for large pages, because a large page mixes hot and cold blocks.
  * Every access is a read of one block.
Each generator is deterministic for a given seed.
"""
import numpy as np

BLOCK_BYTES = 4096


def _zipf_probs(n, alpha):
    p = np.arange(1, n + 1, dtype=np.float64) ** (-alpha)
    return p / p.sum()


def stable(n_blocks, n_accesses, alpha=1.0, seed=0):
    """Stable locality: the same blocks stay popular for the whole trace."""
    rng = np.random.default_rng(seed)
    order = rng.permutation(n_blocks)            # order[r] = block with popularity rank r
    ranks = rng.choice(n_blocks, size=n_accesses, p=_zipf_probs(n_blocks, alpha))
    return order[ranks]


def shifting(n_blocks, n_accesses, n_phases=4, alpha=1.0, seed=0):
    """Changing locality: the trace is split into equal phases, and each phase
    picks a new random set of popular blocks."""
    rng = np.random.default_rng(seed)
    p = _zipf_probs(n_blocks, alpha)
    edges = np.linspace(0, n_accesses, n_phases + 1, dtype=int)
    out = np.empty(n_accesses, dtype=np.int64)
    for a, b in zip(edges[:-1], edges[1:]):
        order = rng.permutation(n_blocks)
        out[a:b] = order[rng.choice(n_blocks, size=b - a, p=p)]
    return out


def uniform(n_blocks, n_accesses, seed=0):
    """No locality: every block is equally likely. Used as a strawman and to check the
    simulator against theory (static placement should hit fast memory with probability
    fast_bytes / working_set_bytes)."""
    rng = np.random.default_rng(seed)
    return rng.integers(0, n_blocks, n_accesses)


WORKLOADS = {"stable": stable, "shifting": shifting, "uniform": uniform}


def make_trace(name, n_blocks, n_accesses, seed=0, **kw):
    return WORKLOADS[name](n_blocks, n_accesses, seed=seed, **kw)
