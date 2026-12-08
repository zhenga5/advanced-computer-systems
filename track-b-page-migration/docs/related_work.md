# Related Work

Sources were found by web search on 2026-12-08. Before submitting, open each link and confirm the
one-line summary matches the paper. Do not add numbers from a paper unless you read them there.

1. **TPP: Transparent Page Placement for CXL-Enabled Tiered Memory.** Maruf et al., ASPLOS 2023.
   [arXiv 2206.02878](https://arxiv.org/abs/2206.02878).
   A Linux kernel mechanism from Meta that demotes cold pages to CXL memory and promotes hot pages
   back to local DRAM. Shows that placement policy matters for real data-center workloads on CXL.

2. **Pond: CXL-Based Memory Pooling Systems for Cloud Platforms.** Li et al., ASPLOS 2023.
   [Microsoft Research](https://www.microsoft.com/en-us/research/publication/pond-cxl-based-memory-pooling-systems-for-cloud-platforms/).
   Uses CXL to pool memory across servers and predicts how much of a VM's memory can live in the
   slower pool without hurting performance too much.

3. **Demystifying CXL Memory with Genuine CXL-Ready Systems and Devices.** Sun et al., MICRO 2023.
   [arXiv 2303.15375](https://arxiv.org/abs/2303.15375).
   Measures real CXL memory devices. Useful for choosing realistic latency and bandwidth parameters
   for the remote tier (check the exact numbers in the paper before quoting them).

4. **HeMem: Scalable Tiered Memory Management for Big Data Applications and Real NVM.**
   Raybuck et al., SOSP 2021. [PDF](https://par.nsf.gov/servlets/purl/10337601).
   User-space tiered memory manager that samples memory accesses to find hot pages and moves them
   between DRAM and slower non-volatile memory.

5. **Nimble Page Management for Tiered Memory Systems.** Yan et al., ASPLOS 2019.
   [NVIDIA Research](https://research.nvidia.com/publication/2019-04_nimble-page-management-tiered-memory-systems).
   Focuses on making migration itself cheaper (for example faster copying and exchanging pages),
   which supports this project's point that migration cost decides whether migration is worth it.

6. **Thermostat: Application-Transparent Page Management for Two-Tiered Main Memory.**
   Agarwal and Wenisch, ASPLOS 2017. [DOI 10.1145/3037697.3037706](https://doi.org/10.1145/3037697.3037706).
   Places huge pages in a two-tier memory and limits the slowdown caused by putting cold data in
   the slow tier.

## Gap this project targets
These systems are full implementations on real hardware with many interacting parts, so it is
hard to see exactly when a single migration pays for itself. This project uses a small,
controlled simulator to isolate one question: how migration cost, remote latency, fast-memory
capacity, and page size decide whether a migration policy beats leaving pages where they are.
