# When Is Page Migration Worth It?

Andrew Zheng | Advanced Computer Systems | Track B, Topic 3: Page Migration in Heterogeneous Memory | December 2026

## Purpose

Some computers have a small amount of fast memory and a larger amount of slower memory. Moving a
popular page into fast memory makes later accesses faster, but moving the page takes time.
This project asks: **when does moving a page save more time than the move costs?**

I built a small simulator with two memory tiers and compared three policies:

1. **Static:** pages stay where they start. This is the baseline.
2. **Access-count:** every 1,000 accesses, swap the most-used remote pages with the least-used fast
   pages, as long as the remote page was used more. It ignores the cost of moving.
3. **Cost-aware:** the same candidates, but a swap happens only if the predicted time saved is
   larger than the time to move both pages.
4. **Oracle (reference only):** the same rule as cost-aware, but using the *actual* number of future accesses instead of a prediction. It is not a realistic policy. It shows how much cost-aware loses by guessing the future from the past.
   
**Motivation.** CXL lets servers add memory capacity, but that memory is slower than local DRAM. Systems such as TPP [1] already move pages between tiers, so deciding *when* a move is worth it is a practical question.

**Expected contribution.** A small, reproducible simulator with hand-checked tests, a comparison of the three policies, and sensitivity results that show where migration helps and where it hurts.

**Scope.** A user-space Python simulator with synthetic traces, one access at a time, and blocking migration. Out of scope: Linux kernel changes, real CXL hardware, multiple threads, and background migration.

**Risks.** Synthetic traces may not match real programs, and the timing parameters are assumed. To reduce this, I explain how the traces are built and sweep the key parameters instead of reporting a single number.

**Metrics.** Total simulated time, fraction of accesses served from fast memory, number of swaps, migration traffic in bytes, fraction of time spent migrating, and p50/p95/p99/p99.9 per-access latency.

## Related work

Tiered memory is already used in real systems. TPP [1] is a Linux mechanism from Meta that moves cold pages to CXL memory and brings hot pages back to local memory, with performance within 1% of using only local memory. Pond [2] pools CXL memory across servers in a cloud and predicts how much of each virtual machine's memory can be placed in the slower pool. Sun et al. [3] measured real CXL memory devices and found that they behave differently from the emulated CXL memory used in earlier studies.

Other work focuses on finding hot pages and moving them cheaply. HeMem [4] finds hot pages by sampling CPU events and migrates them in the background between DRAM and Optane memory. Nimble [5] makes page migration in Linux over 15 times faster, which shows that the cost of moving a page can be reduced but is not free. Thermostat [6] works with huge pages, moving rarely used (cold) data to cheaper slow memory while keeping each application's slowdown under control.

**Gap.** These are full systems on real hardware with many interacting parts, so it is hard to see exactly when a single migration pays for itself. This project uses a small, controlled simulator to isolate that question: how migration cost, remote latency, fast-memory capacity, and page size decide whether migrating beats leaving pages where they are.

## How the simulator works

The simulator (`src/pagemig/sim.py`) processes one memory access at a time.

| Item | Value (assumed) |
| --- | --- |
| Working set | 64 MiB |
| Fast memory | 16 MiB (25% of the working set) |
| Page size | 4 KiB |
| Fast (local) access | 100 ns |
| Slow (remote, CXL-like) access | 250 ns |
| Moving one page | 1,000 ns fixed + page size / 10 GB/s copy |
| One swap (two pages move) | 2 × (1,000 + 410) = 2,819 ns for 4 KiB pages |
| Observation window | last 10,000 accesses |
| Decision interval | every 1,000 accesses |
| Max swaps per decision | 8 |
| Trace length | 1,000,000 accesses, seeds 0, 1, 2 |

**Migration blocks.** When a policy swaps pages, the access that triggered the decision waits for
the whole copy. That stall is added to that access's latency and to the total time. So
`total time = access time + migration time`. Percentiles (p95, p99, p99.9) are computed over the
per-access latencies including stalls.

**Cost-aware rule.** For a remote page *h* and a fast page *c*, the policy assumes each page will
keep the access rate it had in the last 10,000 accesses for the next 10,000 accesses:

```
benefit = (accesses of h in window − accesses of c in window) × (250 − 100) ns
swap only if benefit > swap cost (2,819 ns)
```
The demoted page counts against the benefit because its future accesses become slow.

**Workloads** (`src/pagemig/trace.py`). Both use a Zipf distribution (a few blocks get most
accesses). Popular blocks are scattered randomly across the 64 MiB.
- **Stable:** the same blocks stay popular for the whole trace.
- **Shifting:** the trace has 4 phases and each phase picks new popular blocks.

Every policy gets the same trace and the same seeded random starting placement.

**Page size.** The trace is generated in 4 KiB blocks. For larger pages, blocks are grouped into
pages (`page = block // blocks_per_page`). The working set (64 MiB), fast memory (16 MiB), and the
access stream stay the same. Only the page size and therefore the copy cost change.

## Correctness checks

`tests/test_sim.py` (22 tests, all pass). Run with `python -m pytest -q`.

- **Hand example:** fast memory holds page A, slow holds B, trace is B, B, B, B, swap cost 3,000 ns.
  Static takes 4 × 250 = **1,000 ns**. Forcing a swap after the first access takes
  250 + 3,000 + 100 + 100 + 100 = **3,550 ns**. The simulator gives both exactly.
- That forced swap raises local accesses from 0% to 75% but is slower. This is the simplest
  example of migration hurting.
- Access-count makes that bad swap. Cost-aware refuses it (150 ns saved < 3,000 ns cost) and
  takes 1,000 ns. With 100 accesses to B, cost-aware does swap and beats static.
- On real traces: fast memory stays exactly full, total time equals access time plus migration
  time, migration traffic equals 2 × swaps × page size, and traces and starting placements are
  identical for every policy.

  - **Checks against theory.** With uniform traffic, static placement serves 25% of accesses from fast memory, which equals the fast-memory fraction, and averages 212.5 ns per access (0.25 × 100 + 0.75 × 250). With the stable Zipf trace, static's fast-memory fraction matches the value computed directly from the Zipf formula within 0.01, for both 4 KiB and 64 KiB pages.
- **Uniform traffic.** Cost-aware never migrates, because no page is reliably hotter than another. Access-count still swaps and ends up slower than static.
- **Oracle.** On B × 100 with a 40-access window, the oracle swaps right after the first access: 250 + 3,000 + 99 × 100 = 13,150 ns. Its view of the future matches the trace exactly.
- **Decision interval.** The number of swaps never exceeds 8 per decision.

## Results

### 1. Base configuration

![Base runtime](plots/base_runtime.png)

| Workload | Policy | Time (ms) | Fast-memory accesses | Swaps | Traffic (MB) | Time migrating |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Stable | Static | 212.2 ± 5.0 | 25.2% | 0 | 0 | 0% |
| Stable | Access-count | 155.6 ± 0.1 | 78.0% | 8,000 | 65.5 | 14.5% |
| Stable | Cost-aware | 155.9 ± 1.3 | 62.9% | 89 | 0.7 | 0.2% |
| Shifting | Static | 210.6 ± 3.7 | 26.3% | 0 | 0 | 0% |
| Shifting | Access-count | 161.8 ± 0.1 | 73.9% | 8,000 | 65.5 | 13.9% |
| Shifting | Cost-aware | 159.0 ± 0.4 | 61.2% | 303 | 2.5 | 0.5% |
| Stable | Oracle | 155.7 ± 1.3 | 63.0% | 89 | 0.7 | 0.2% |
| Shifting | Oracle | 158.2 ± 0.4 | 61.8% | 302 | 2.5 | 0.5% |

(± is the sample standard deviation over 3 seeds.)

Both migration policies are about 25% faster than static. They get there differently.
Access-count uses its full 8 swaps at every decision and spends about 14% of its time copying.
Cost-aware makes about 1% as many swaps, keeps fewer accesses in fast memory, and ends up equally
fast or slightly faster. On the shifting workload cost-aware swaps more (303 vs 89) because it has
to react each time the popular pages change. The oracle is only 0.1 to 0.8 ms faster than cost-aware. 
Knowing the future exactly barely helps, so cost-aware's prediction is not what holds it back. 
Section 6 shows that the length of the observation window matters much more.

**Tail latency.** p95 and p99 are 250 ns for every policy, which is just the remote latency.
Stalls happen on only 1 in 1,000 accesses (one per decision), so they do not reach p99. They show
up at p99.9 (272 ns for access-count) and in the maximum: one access waits about 22.8 µs when
8 swaps happen together. With blocking migration, the cost lands as rare, very long stalls.

### 2. Migration bandwidth: where migration hurts

![Migration bandwidth sweep](plots/sweep_migration_bw.png)

At 0.5 GB/s, access-count takes **286 ms**, which is **36% slower than static (211 ms)**, even
though it serves 74% of accesses from fast memory compared with 26% for static. It spends 51% of
its time copying pages. Cost-aware sees the higher cost and swaps only 30 times, taking 182 ms.
More fast-memory accesses do not mean less time when moving pages is expensive.

### 3. Page size

![Page size sweep](plots/sweep_page_size.png)

Larger pages cost more to copy, and because popular blocks are scattered, a large page mixes a
few hot blocks with many cold ones. At 64 KiB, access-count is slower than static
(268 vs 210 ms) and spends 45% of its time migrating. At 2 MiB it is 303 ms, and cost-aware makes
**no** swaps at all, so it equals static (213 ms). Cost-aware is never worse than static here,
because it only moves when it predicts a gain.

### 4. Fast-memory capacity

![Capacity sweep](plots/sweep_fast_capacity.png)

With fast memory at 6.25% of the working set, static is slowest (241 ms) because only about 6% of
accesses are fast. Migration helps most here (about 170 ms for both policies). As fast memory
grows to 50%, static improves to 178 ms and the gap shrinks.

### 5. Remote latency

![Remote latency sweep](plots/sweep_remote_latency.png)

When remote memory is only 150 ns, each move saves little per access. Access-count barely beats
static (134 vs 137 ms) while cost-aware wins (124 ms). When remote memory is 400 ns, moving is
worth more, and access-count is slightly better than cost-aware (189 vs 194 ms) because
cost-aware is too cautious.

### 6. Observation window and decision interval

![Observation window sweep](plots/sweep_observation_window.png)

The observation window is how many recent accesses the policies count. Cost-aware also uses it as its prediction horizon: it assumes a page's recent count will repeat over the next window. With a short window (2,000 accesses), counts are small, almost no swap looks worth 2,819 ns, and cost-aware makes only 19 to 65 swaps, ending up slower than access-count (172 to 174 ms vs 161 to 168 ms). With a long window (50,000 accesses), more swaps pass the test, and cost-aware becomes the fastest policy: 149.0 ms on the shifting workload and 142.7 ms on the stable workload. The oracle follows the same pattern, which confirms that the horizon, not the prediction, is the main limit.

![Decision interval sweep](plots/sweep_decision_interval.png)

The decision interval is how often policies may swap. Deciding every 250 accesses makes access-count **slower than static** (222 to 225 ms vs about 211 ms): it makes 32,000 swaps and spends about 40% of its time copying. This is another case where migration hurts. Deciding every 4,000 accesses limits access-count to 2,000 swaps, and it becomes the fastest policy (143.6 ms stable, 154.0 ms shifting). Cost-aware stays between 155 and 161 ms at every interval, because its cost check, not the interval, limits how often it swaps.

## Conclusions

- Migration is worth it when the time saved per access is large and moving a page is cheap.
- A policy can raise the fraction of fast-memory accesses and still be slower, because it spends
  too much time copying. This happened with access-count at low bandwidth and large pages.
- Checking cost before moving avoided every case where migration hurt, at the price of being
  slightly too cautious when remote memory is very slow.

## Limitations

- Synthetic traces with no spatial locality. Real programs often have it, which would help large
  pages.
- Single thread, blocking migration. Real systems copy pages in the background, which spreads the
  cost out but uses memory bandwidth.
- All latencies and costs are assumed. They are swept, but not calibrated to real CXL hardware.
- Cost-aware predicts the future from the recent past. It reacts late after a phase change.
- Reads and writes cost the same.

## Failed ideas and observations

- **First simulator version: migration made everything slower.** An earlier version decided migrations every 10,000 accesses over 16,384 pages and promoted any page that was accessed in the last interval. Most pages were touched only once or twice per interval, so the policies kept moving pages that were not actually popular. Every migration policy ended up slower than static placement, even on the stable workload, and a test I wrote expecting migration to beat static failed. This showed that a policy needs a way to ignore one-off accesses, which led to the cost-aware rule.

- **Page size sweep that changed two things at once.** The first page-size sweep kept the number of pages fixed, so larger pages also meant a larger working set. The results could not be interpreted. I changed it so the working set (64 MiB) and fast memory (16 MiB) stay fixed in bytes and the same access stream is used for every page size.

- **Expected migration stalls to show up in p95/p99. They did not.** p95 and p99 stayed at exactly 250 ns for every policy. Migration happens at most once per 1,000 accesses, so stalls affect at most 0.1% of accesses, which is below p99. I added p99.9 and maximum latency, where the stalls do appear (up to about 22.8 µs).

- **Access-count churns.** Access-count used its full 8 swaps at every decision (8,000 swaps per run). Many pages in the Zipf tail have nearly equal access counts, so it keeps swapping pages that are almost equally popular, spending about 14% of its time copying for little benefit.

- **Cost-aware is sometimes too cautious.** With 400 ns remote memory, cost-aware (194 ms) was slightly slower than access-count (189 ms). Its prediction assumes recent access counts continue, which undervalues swaps when the latency gap is large.

- **The page-size study cannot show the benefit of large pages.** Popular blocks are scattered randomly, so a large page mixes a few hot blocks with many cold ones. At 2 MiB, cost-aware never migrates. Real programs usually have spatial locality, so this result is a limit of the synthetic trace, not a general conclusion about huge pages.
## Next steps

- Add spatial locality to the traces and repeat the page-size sweep.
- Model background (non-blocking) migration that competes for bandwidth.
- Vary the observation window and decision interval.
- Calibrate latencies from a CXL characterization paper.

## How to reproduce

Run from `track-b-page-migration/` in Ubuntu/WSL:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                      # 13 tests
python scripts/run_experiments.py        # about 3 minutes, writes results/results.csv
python scripts/make_plots.py             # writes plots/*.png
```

| Path | Contents |
| --- | --- |
| `src/pagemig/` | simulator (`sim.py`), policies (`policies.py`), traces (`trace.py`) |
| `configs/default.json` | all parameters and sweep values |
| `scripts/` | experiment runner and plotting |
| `tests/` | correctness checks |
| `results/results.csv` | raw results, one row per run |
| `plots/` | figures |
| `docs/` | related work notes |

## AI use

ChatGPT helped to outline the project, discuss migration policies and experiment ideas, and organize instructions for my WSL environment. AI also helped with testing and edit the structure of the tests to fit the assignment's rubric more accurately, interpreted the simulator’s behavior and results, and explained the findings more clearly in the report. Also helped generate and analyze the plots/results when proven difficult. Additionally helped in the writing and phrasing of the report as conveying the results proved to be difficult and made edits to fit the standards and requirements of the assignment.


## References

1. H. A. Maruf et al., "TPP: Transparent Page Placement for CXL-Enabled Tiered-Memory," ASPLOS 2023. [arXiv 2206.02878](https://arxiv.org/abs/2206.02878).
2. H. Li et al., "Pond: CXL-Based Memory Pooling Systems for Cloud Platforms," ASPLOS 2023. [Microsoft Research](https://www.microsoft.com/en-us/research/publication/pond-cxl-based-memory-pooling-systems-for-cloud-platforms/).
3. Y. Sun et al., "Demystifying CXL Memory with Genuine CXL-Ready Systems and Devices," MICRO 2023. [arXiv 2303.15375](https://arxiv.org/abs/2303.15375).
4. A. Raybuck, T. Stamler, W. Zhang, M. Erez, S. Peter, "HeMem: Scalable Tiered Memory Management for Big Data Applications and Real NVM," SOSP 2021. [PDF](https://par.nsf.gov/servlets/purl/10337601).
5. Z. Yan, D. Lustig, D. Nellans, A. Bhattacharjee, "Nimble Page Management for Tiered Memory Systems," ASPLOS 2019. [NVIDIA Research](https://research.nvidia.com/publication/2019-04_nimble-page-management-tiered-memory-systems).
6. N. Agarwal, T. F. Wenisch, "Thermostat: Application-transparent Page Management for Two-tiered Main Memory," ASPLOS 2017. [DOI 10.1145/3037697.3037706](https://doi.org/10.1145/3037697.3037706).
