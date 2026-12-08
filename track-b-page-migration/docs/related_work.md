# Related Work

Each source below was opened on 2026-12-08 and its title, authors, and venue checked against the
linked page. Summaries describe each paper's abstract. Numbers quoted are the papers' own claims.

1. **TPP: Transparent Page Placement for CXL-Enabled Tiered-Memory.**
   H. A. Maruf, H. Wang, A. Dhanotia, J. Weiner, N. Agarwal, P. Bhattacharya, C. Petersen,
   M. Chowdhury, S. Kanaujia, P. Chauhan. ASPLOS 2023. DOI 10.1145/3582016.3582063.
   [arXiv 2206.02878](https://arxiv.org/abs/2206.02878).
   Studies memory use in Meta's data centers and finds that cold pages can live in slower
   CXL memory. TPP is an operating-system mechanism that demotes cold pages to CXL memory, keeps
   free space in local memory for new allocations, and quickly promotes hot pages back. The authors
   report performance within 1% of an all-local-memory baseline.

2. **Pond: CXL-Based Memory Pooling Systems for Cloud Platforms.**
   H. Li, D. S. Berger, S. Novakovic, L. Hsu, D. Ernst, P. Zardoshti, M. Shah, S. Rajadnya, S. Lee,
   I. Agarwal, M. D. Hill, M. Fontoura, R. Bianchini. ASPLOS 2023.
   [Microsoft Research](https://www.microsoft.com/en-us/research/publication/pond-cxl-based-memory-pooling-systems-for-cloud-platforms/).
   Uses CXL to share a pool of memory between servers in a cloud. Machine-learning models predict
   how much of each virtual machine's memory can go in the slower pool. The authors report a 7%
   DRAM cost reduction with performance within 1-5% of using only local memory.

3. **Demystifying CXL Memory with Genuine CXL-Ready Systems and Devices.**
   Y. Sun, Y. Yuan, Z. Yu, R. Kuper, C. Song, J. Huang, H. Ji, S. Agarwal, J. Lou, I. Jeong,
   R. Wang, J. H. Ahn, T. Xu, N. S. Kim. MICRO 2023. DOI 10.1145/3613424.3614256.
   [arXiv 2303.15375](https://arxiv.org/abs/2303.15375).
   Measures three real CXL memory devices on a 4th-generation Intel Xeon system and finds that
   they behave differently from the emulated CXL memory used in earlier research. Proposes a page
   allocation policy (Caption) that decides how many pages to place in CXL memory.

4. **HeMem: Scalable Tiered Memory Management for Big Data Applications and Real NVM.**
   SOSP 2021. [Paper PDF](https://par.nsf.gov/servlets/purl/10337601),
   [artifact page](https://sysartifacts.github.io/sosp2021/summaries/hemem).
   A user-level memory manager for DRAM plus Intel Optane non-volatile memory. It finds hot pages
   by sampling CPU events instead of scanning page tables, migrates pages in the background, and
   keeps write-heavy data in DRAM.
    A. Raybuck, T. Stamler, W. Zhang, M. Erez, S. Peter. SOSP 2021. [Paper PDF](https://par.nsf.gov/servlets/purl/10337601),

5. **Nimble Page Management for Tiered Memory Systems.**
   Z. Yan, D. Lustig, D. Nellans, A. Bhattacharjee. ASPLOS 2019.
   [NVIDIA Research](https://research.nvidia.com/publication/2019-04_nimble-page-management-tiered-memory-systems).
   Makes page migration in Linux much faster with huge-page migration, multi-threaded and
   concurrent copying, and swapping two pages in one step. The authors report over 15x higher
   migration throughput. This supports the point that migration cost decides whether migration
   pays off.

6. **Thermostat: Application-transparent Page Management for Two-tiered Main Memory.**
   N. Agarwal, T. F. Wenisch. ASPLOS 2017.
   [DOI 10.1145/3037697.3037706](https://doi.org/10.1145/3037697.3037706).
   Manages page placement in a two-tier main memory without changing applications.
   Uses huge pages and moves rarely used (cold) data to cheaper slow memory without changing
   applications, while controlling how much each application slows down. (Described in the
   first author's PhD thesis abstract, [Deep Blue](https://deepblue.lib.umich.edu/items/05053593-3f16-4016-955f-1d49421314cb/full).)

## Gap this project targets
These systems are full implementations on real hardware with many interacting parts, so it is
hard to see exactly when a single migration pays for itself. This project uses a small,
controlled simulator to isolate one question: how migration cost, remote latency, fast-memory
capacity, and page size decide whether a migration policy beats leaving pages where they are.
