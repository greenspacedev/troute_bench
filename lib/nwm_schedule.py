#!/usr/bin/env python3
"""Count the NWM CONUS channel routing schedule for one day from the public bucket.

  nwm_schedule.py YYYYMMDD

Per configuration: cycles, file kind (f = forecast, tm = analysis), last lead, files per cycle,
from the CONUS channel_rt files in gs://national-water-model. The operational load constants in
summarize.py come from this (2026-12-03). Standard library only.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import defaultdict

day = sys.argv[1]
cfgs = ["short_range", "medium_range_mem1", "medium_range_mem2", "medium_range_mem3", "medium_range_mem4",
        "medium_range_mem5", "medium_range_mem6", "medium_range_no_da", "medium_range_blend",
        "long_range_mem1", "long_range_mem2", "long_range_mem3", "long_range_mem4",
        "analysis_assim", "analysis_assim_no_da", "analysis_assim_extend", "analysis_assim_extend_no_da",
        "analysis_assim_long", "analysis_assim_long_no_da"]
rx = re.compile(r"nwm\.t(\d\d)z\.\w+?\.channel_rt(?:_\d)?\.(f|tm)(\d+)\.conus\.nc$")
tot = 0
for c in cfgs:
    names, tok = [], None
    while True:
        q = {"prefix": f"nwm.{day}/{c}/", "fields": "items(name),nextPageToken", "maxResults": "1000"}
        if tok: q["pageToken"] = tok
        d = json.load(urllib.request.urlopen("https://storage.googleapis.com/storage/v1/b/national-water-model/o?" + urllib.parse.urlencode(q)))
        names += [i["name"] for i in d.get("items", [])]
        tok = d.get("nextPageToken")
        if not tok: break
    cyc = defaultdict(list)
    for n in names:
        m = rx.search(n)
        if m: cyc[m[1]].append((m[2], int(m[3])))
    if not cyc:
        print(f"{c:30s} no conus channel_rt"); continue
    kinds = {k for v in cyc.values() for k, _ in v}
    leads = sorted({max(x for _, x in v) for v in cyc.values()})
    nfiles = sorted({len(v) for v in cyc.values()})
    print(f"{c:30s} cycles {len(cyc):2d}  kind {'/'.join(sorted(kinds))}  max lead/tm {leads}  files/cycle {nfiles}")
