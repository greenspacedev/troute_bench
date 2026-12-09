# Faster job preparation: one id type mismatch

Patch 0009 for [CIROH-UA/t-route](https://github.com/CIROH-UA/t-route) `d29f663`. Apply it with
`patch -p1 -F0` after `../all-fixes/` 0001-0005, 0007 and 0008.

## What it does

Without a domain mask, the parameter table's river ids keep the RouteLink's int32 type (NWM v2.1
CONUS), while each cluster selects its rows with int64 keys. pandas then converts all 2.78 million
ids and rebuilds the index for every cluster. The patch casts `param_df`'s and `q0`'s ids to int64
once per call, in the `by-subnetwork-jit-clustered` branch. Nothing is cached between calls.

It changes nothing where the ids are already int64: masked domains, and configurations where
`synthetic_wb_segments` is not empty (the default).

## Flows

Bit-identical with and without 0009 (Linux x86_64): CONUS (24 h, 6 h loops), a Mississippi mask
(72 h), and t-route's LowerColorado_TX test case with reservoirs and data assimilation.

## Timing

January 2018, NWM v2.1 CONUS, Apple M4 Max, 12 workers, subnetwork target size 10,000, no data
assimilation, waterbodies off, output off, cold start. One run each.

| Loops | Without 0009 | With 0009 |
|---|---|---|
| 24 h | 2,162 s | 877 s |
| 48 h | 1,473 s | 846 s |

The month-long runs' flows were not compared.
