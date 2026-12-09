#!/usr/bin/python3
"""Stands in for `makedf` when DA_FILE is set: cut this run's window out of a DA table that
was built beforehand (long CONUS windows need a paced download), instead of querying USGS."""
import argparse

import pandas as pd

p = argparse.ArgumentParser()
p.add_argument("--start", required=True)
p.add_argument("--nts", type=int, required=True)
p.add_argument("--output", required=True)
a, _ = p.parse_known_args()
want = pd.date_range(pd.Timestamp(a.start.replace("_", " ")), periods=a.nts + 1, freq="300s")
df = pd.read_feather("/tb/da.feather")
df.columns = pd.to_datetime(df.columns)
missing = want.difference(df.columns)
if len(missing):
    raise SystemExit(f"DA_FILE does not cover the run: {len(missing)} times missing from {missing[0]}")
df[want].to_feather(a.output)
print(f"DA table from DA_FILE: {len(df)} links x {len(want)} times")
