# t-route changes used by the fixed variants

Base: [greenspacedev/t-route](https://github.com/greenspacedev/t-route) `feather-da-multiloop`
`8c55a5d` (the `baseline-long` variant). None of these commits is on that fork or upstream yet.

- `all-fixes/`: the 8 patches of t-route `4f8337f`, as used for the water-year run (X1.7).
- `ref-fixes/`: t-route `a96e0b3`: the two lookup fixes plus the two fixes that change output,
  without the later speed changes. Used as the reference for `all-fixes`.
- `./setup.sh` builds the bare repo the variants read, with the same commit IDs.

| `all-fixes` patch | What it does | Changes output? |
|---|---|---|
| 0001 | casts the lateral-inflow ids to the parameter table's integer type once, not on every subnetwork lookup | no |
| 0002 | selects the parameter columns once, not for every cluster | no |
| 0003 | no deep copy of the subnetwork lists every loop | no |
| 0004 | hands each cluster to a worker as soon as it is prepared | no |
| 0005 | cheaper membership tests and table building | no |
| 0006 | each loop gets only the gauge-observation columns it can read | no |
| 0007 | kernel: defines `Qj` and `C1..C4` before `secant2_h` reads them (same change as the kernel part of NGWPC/t-route `2bd0c0c2`, Taher Chegini) | **yes** |
| 0008 | a gauge at a cluster boundary starts from its observation at t0 | **yes** |

"No" for 0001 and 0002 was checked bit for bit against unmodified t-route on CONUS (1 and 3
days). For 0003 to 0006 it was checked as `all-fixes` against `ref-fixes`, which both include
0007 and 0008; without 0007, some of these runs differed from each other in the last digits.
