# t-route versions and results

This repo is the index: what is being tested, where its code is, and where its results are.
The code lives on branches of [greenspacedev/t-route](https://github.com/greenspacedev/t-route). All build on CIROH-UA/t-route
`d29f663`.

## Versions

| Version | Branch | Commit | Variant file | Contents |
|---|---|---|---|---|
| Unmodified | [CIROH d29f663](https://github.com/CIROH-UA/t-route/tree/d29f663ac23f435b2e5c176f6e0d22ac4528c6a6) | `d29f663` | | Upstream as is. Used for the January 2018 runs |
| Base | [bench/base](https://github.com/greenspacedev/t-route/tree/bench/base) | `8ee0bc6` | `variants/bench-base.env` | + feather DA fix, needed for multi-loop runs with data assimilation |
| Speed only | [bench/perf](https://github.com/greenspacedev/t-route/tree/bench/perf) | `12f2b46` | `variants/bench-perf.env` | base + seven speed patches |
| Corrected kernel | [bench/kernel](https://github.com/greenspacedev/t-route/tree/bench/kernel) | `a51b9be` | `variants/bench-kernel.env` | base + James Halgren's kernel fixes 0001-0008 |
| **Speed + corrected kernel** | [bench/perf-kernel](https://github.com/greenspacedev/t-route/tree/bench/perf-kernel) | `f5dc382` | `variants/bench-perf-kernel.env` | both |

The kernel fixes come from [jameshalgren/troute-lab](https://github.com/jameshalgren/troute-lab/tree/main/repro/kernel_fixes)
(MIT), several of them Taher Chegini's work; each commit names its source patch and author.

Not on any of these branches: the fix that starts a gauge at a cluster boundary from its
observation. It changes output and only matters with data assimilation on.

## Which comparisons should match

- `perf-kernel` against `kernel`: bit for bit.
- `perf` against `base`: only to within t-route's own run-to-run variation, because the shipped
  kernel reads variables before setting them.
- `kernel` against `base`: differs by design.

All four compile (2026-12-09). None has been run yet.

## Results so far (earlier builds)

| Results | Build | Where |
|---|---|---|
| Water year 2022, CONUS | tags `archive/all-fixes`, `archive/ref-fixes` | [experiments/X1.7.md](experiments/X1.7.md) |
| 30 days, one VPU | `baseline-long` (same code as base) | [experiments/](experiments/) |
| January 2018, current code + speed patches + one-line kernel fix | [d29f663-speed-fixes](https://github.com/greenspacedev/t-route/tree/d29f663-speed-fixes) | [patches/t-route/prep-speed](patches/t-route/prep-speed/) (877 s) |

The `archive/*` tags are the earlier working branches, kept so that past results stay
reproducible. `patches/` is kept for the same reason; new work goes on the `bench/` branches.
