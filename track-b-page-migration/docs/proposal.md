# Proposal: When Is Page Migration Worth It?

## Problem
A computer has a small amount of fast local memory and a larger amount of slower remote memory
(a simplified CXL-attached tier). Moving a popular page into fast memory makes later accesses
faster, but the move itself takes time and bandwidth. The question is when the time saved is
larger than the time spent moving pages.

## Motivation
CXL memory lets servers add memory capacity, but that memory is slower than local DRAM. Linux and
research systems (TPP, HeMem) already move pages between tiers, so choosing *when* to move a page
is a practical problem.

## Baseline
Static placement: pages stay in their starting tier. Every policy starts from the same seeded
random placement and sees the same trace.

## Policies compared
1. Static placement (baseline).
2. Access-count migration: swap a remote page into fast memory when it was accessed more often
   than a fast page in the recent window. Ignores cost.
3. Cost-aware migration: swap only when the predicted time saved is larger than the cost of
   moving both pages.

## Expected contribution
A small, reproducible simulator with hand-checked tests, a comparison of the three policies, and
sensitivity results that show where migration helps and where it hurts.

## Scope
In: a user-space Python simulator, synthetic traces, one access at a time, blocking migration.
Out: Linux kernel changes, real CXL hardware, multiple threads, overlapping migration with work.

## Risks
- Synthetic traces may not match real programs. I explain how they are built and vary settings.
- The timing model is simple. Its assumptions are written down and the key ones are swept.
- Results depend on chosen parameters (for example the migration cost), so I report sweeps
  instead of a single number.

## Metrics
Total simulated time, local and remote access fractions, number of swaps, migration traffic in
bytes, fraction of time spent migrating, and p50/p95/p99/p99.9 per-access latency.
