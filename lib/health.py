#!/usr/bin/env python3
"""Sanity checks on each run's kept data: runs/<cycle>/<variant>/r<n>/health.json.

  (run by ./bench.sh health, and at the end of ./bench.sh run, inside the t-route image:
   needs xarray, pandas, numpy)
  health.py BATCH_DIR

For every run that kept its data (KEEP=first: repeat 1):
  - t-route output (all loop files): NaN / non-finite / negative values of flow, velocity
    and depth (negative flow at DA gages whose USGS data is negative is marked as such); segments with depth > 100 m and > 1000 m (and the worst ones); whether
    nudge is all NaN; output times continuous across loop files (no gaps or overlaps,
    one step) and covering the run (run_hours, when known);
  - the DA dataframe (da/troute_da.feather): gages, time steps, share of observed values,
    gages with no observation at all;
  - the restart (restart/troute_restart.nc): links, NaN, links starting at zero flow.
Each check is ok / warn / fail with a short note; summarize.py shows them in summary.md.
Files are read one at a time, so year-long runs fit in memory.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

DEPTH_WARN_M = (100.0, 1000.0)


def check(name, status, note, **data):
    return {"check": name, "status": status, "note": note, **data}


def outputs(d, run_hours):
    """Checks on all loop output files, and the output segment ids (None without files)."""
    files = sorted((d / "outputs/troute").glob("troute_output_*.nc"))
    if not files:
        return [check("output files", "fail", "no troute_output_*.nc")], None
    stats = {v: {"nan": 0, "inf": 0, "neg": 0, "n": 0, "min": np.inf, "max": -np.inf}
             for v in ("flow", "velocity", "depth")}
    deep = {}             # feature_id -> max depth, for segments over the lower threshold
    negs = {}             # feature_id -> min flow, for segments with negative flow
    nudge_n = nudge_finite = 0
    times, seg_ids = [], None
    pruned = (d / "outputs/troute/.pruned").exists()   # only some files kept (PRUNE_OUTPUT_H)
    file_gaps = 0
    seg_mismatch = 0
    for f in files:
        with xr.open_dataset(f) as ds:
            fid = ds["feature_id"].values
            if seg_ids is None:
                seg_ids = fid
            elif len(fid) != len(seg_ids) or not np.array_equal(fid, seg_ids):
                seg_mismatch += 1
            ft = pd.DatetimeIndex(ds["time"].values)
            times.extend(ft)
            if len(ft) > 2:
                steps = pd.Series(ft).diff().dropna()
                file_gaps += int((steps != steps.mode().iloc[0]).sum())
            for v, s in stats.items():
                if v not in ds:
                    continue
                a = ds[v].values
                s["n"] += a.size
                s["nan"] += int(np.isnan(a).sum())
                s["inf"] += int(np.isinf(a).sum())
                fin = a[np.isfinite(a)]
                if fin.size:
                    s["neg"] += int((fin < 0).sum())
                    s["min"] = min(s["min"], float(fin.min()))
                    s["max"] = max(s["max"], float(fin.max()))
                if v == "flow" and s["neg"]:
                    axis = tuple(i for i, dim in enumerate(ds[v].dims) if dim != "feature_id")
                    fmin = np.nanmin(np.where(np.isfinite(a), a, np.nan), axis=axis) if axis else a
                    for i in np.flatnonzero(fmin < 0):
                        negs[int(fid[i])] = min(negs.get(int(fid[i]), 0.0), float(fmin[i]))
                if v == "depth":
                    axis = tuple(i for i, dim in enumerate(ds[v].dims) if dim != "feature_id")
                    dmax = np.nanmax(np.where(np.isfinite(a), a, np.nan), axis=axis) if axis else a
                    for i in np.flatnonzero(dmax > DEPTH_WARN_M[0]):
                        deep[int(fid[i])] = max(deep.get(int(fid[i]), 0.0), float(dmax[i]))
            if "nudge" in ds:
                a = ds["nudge"].values
                nudge_n += a.size
                nudge_finite += int(np.isfinite(a).sum())
    out = [check("output files", "ok", f"{len(files)} file(s), {len(seg_ids)} segments",
                 files=len(files), segments=int(len(seg_ids)))]
    if seg_mismatch:
        out.append(check("segments", "fail", f"{seg_mismatch} file(s) with different feature_ids than the first"))
    for v, s in stats.items():
        if not s["n"]:
            continue
        bad = s["nan"] + s["inf"]
        status = "fail" if bad else ("warn" if s["neg"] else "ok")
        note = (f"min {s['min']:.4g}, max {s['max']:.4g}; NaN {s['nan']}, inf {s['inf']}, "
                f"negative {s['neg']} of {s['n']}")
        extra = {}
        if v == "flow" and negs:
            worst_neg = sorted(negs.items(), key=lambda kv: kv[1])[:5]
            note += (f" ({len(negs)} segments; most negative "
                     + ", ".join(f"{k} ({x:.3g})" for k, x in worst_neg) + ")")
            extra = {"neg_segments": len(negs), "worst_neg": [[k, round(x, 3)] for k, x in worst_neg]}
        out.append(check(v, status, note, **{k: (None if np.isinf(x) else x) for k, x in s.items()}, **extra))
    over = {t: sum(1 for x in deep.values() if x > t) for t in DEPTH_WARN_M}
    worst = sorted(deep.items(), key=lambda kv: -kv[1])[:5]
    out.append(check("depth > 100 m / > 1000 m", "warn" if over[DEPTH_WARN_M[0]] else "ok",
                     f"{over[DEPTH_WARN_M[0]]} / {over[DEPTH_WARN_M[1]]} segments"
                     + (f"; worst {', '.join(f'{k} ({v:.0f} m)' for k, v in worst)}" if worst else ""),
                     over_100=over[DEPTH_WARN_M[0]], over_1000=over[DEPTH_WARN_M[1]],
                     worst=[[k, round(v, 1)] for k, v in worst]))
    if nudge_n:
        out.append(check("nudge", "warn" if nudge_finite == 0 else "ok",
                         "all NaN (t-route writes no nudge values here; DA can still be active)"
                         if nudge_finite == 0 else f"{nudge_finite} of {nudge_n} values set",
                         finite=nudge_finite, n=nudge_n))
    t = pd.DatetimeIndex(sorted(times))
    if len(t) > 1:
        dt = pd.Series(t).diff().dropna()
        step = dt.mode().iloc[0]
        dups = int(t.duplicated().sum())
        gaps = file_gaps if pruned else int((dt > step).sum())
        expected = int(pd.Timedelta(hours=run_hours) / step) if run_hours and not pruned else None
        status = "fail" if dups or gaps else ("warn" if expected and len(t) != expected else "ok")
        out.append(check("output times", status,
                         f"{len(t)} times {t[0]} .. {t[-1]}, step {step}; duplicates {dups}, gaps {gaps}"
                         + (f"; expected {expected}" if expected else "")
                         + ("; outputs pruned, gaps counted within files" if pruned else ""),
                         n=len(t), first=str(t[0]), last=str(t[-1]), step_s=step.total_seconds(),
                         duplicates=dups, gaps=gaps, expected=expected))
    return out, seg_ids


# Agreement with the NWM's own routed flow (the `streamflow` in the forcing files). A guard
# against gross errors only, so that a timed run does the full workload (a time shift, missing
# forcing, reservoirs off): it is not an accuracy study. Fails on a +-1 h lag that fits better
# than 0, or when the median over sampled times is off by more than 25 % (ungaged reaches, or
# total flow); otherwise it only reports. Healthy 03W runs: median 0.2-0.4 % (AnA, 6 h to 30 d);
# single storm hours reach ~9 % and total flow +-10 %.
NWM_MIN_FLOW = 1.0                 # m3/s: relative differences only where NWM flow exceeds this
NWM_UNGAGED_FAIL = 0.25            # median over times of the median |t-route - NWM| / NWM, ungaged
NWM_TOTAL_FAIL = 0.25              # |median over times of the total flow ratio - 1|
NWM_SAMPLES = 24                   # output times compared, spread over the run


def _forcing_by_valid(d):
    """{valid time: forcing file} for chained runs: file 'YYYYMMDDHHMM.CHRTOUT_DOMAIN1' holds
    the NWM flow valid one hour after its name (t-route applies it over the following hour)."""
    out = {}
    for f in sorted((d / "channel_forcing").glob("*.CHRTOUT_DOMAIN1")):
        if not f.exists():          # a link whose cache is not mounted here
            continue
        try:
            out[pd.Timestamp(f.name[:12]) + pd.Timedelta(hours=1)] = f
        except ValueError:
            continue
    return out


def _nwm_flow(f, segments):
    with xr.open_dataset(f) as ds:
        s = pd.Series(ds["streamflow"].values.astype("float64"), index=ds["feature_id"].values.astype(np.int64))
    return s.reindex(segments).values


def _diffs(tr, nwm, gaged):
    ok = np.isfinite(tr) & np.isfinite(nwm)
    big = ok & (nwm > NWM_MIN_FLOW)
    rel = np.abs(tr - nwm) / np.where(nwm > 0, nwm, np.nan)
    ung, gag = big & ~gaged, big & gaged
    return {
        "ungaged_median": float(np.nanmedian(rel[ung])) if ung.any() else None,
        "ungaged_p90": float(np.nanpercentile(rel[ung], 90)) if ung.any() else None,
        "gaged_median": float(np.nanmedian(rel[gag])) if gag.any() else None,
        "total_ratio": float(tr[ok].sum() / nwm[ok].sum()) if ok.any() and nwm[ok].sum() > 0 else None,
        "n": int(big.sum()),
    }


def vs_nwm(d, segments):
    """t-route flow vs the NWM's own streamflow in the forcing files, at sampled output times."""
    if segments is None:
        return []
    forcing = _forcing_by_valid(d)
    if not forcing:
        return [check("vs NWM", "warn", "no forcing files to compare with (kept only with CACHE=shared, "
                      "or KEEP=all)")]
    seg = np.asarray(segments, dtype=np.int64)
    f_da = d / "da/troute_da.feather"
    gaged = np.zeros(len(seg), bool)
    if f_da.exists():
        gaged = np.isin(seg, pd.read_feather(f_da).index.astype(np.int64))
    # output times -> (file, index)
    where = {}
    for f in sorted((d / "outputs/troute").glob("troute_output_*.nc")):
        with xr.open_dataset(f) as ds:
            for i, t in enumerate(pd.DatetimeIndex(ds["time"].values)):
                where[t] = (f, i)
    common = sorted(t for t in where if t in forcing)
    if not common:
        return [check("vs NWM", "fail", "no output time matches a forcing valid time (time convention?)")]
    pick = sorted(set(np.linspace(0, len(common) - 1, min(NWM_SAMPLES, len(common))).round().astype(int)))
    times = [common[i] for i in pick]

    def tr_flow(t):
        f, i = where[t]
        with xr.open_dataset(f) as ds:
            s = pd.Series(ds["flow"].isel(time=i).values.astype("float64"),
                          index=ds["feature_id"].values.astype(np.int64))
        return s.reindex(seg).values

    # lag: does t-route at T match NWM at T best, or an hour off? (first samples past hour 3)
    lag_votes = {-1: [], 0: [], 1: []}
    for t in [x for x in times if x - common[0] >= pd.Timedelta(hours=3)][:3]:
        tr = tr_flow(t)
        for lag in lag_votes:
            v = t + pd.Timedelta(hours=lag)
            if v in forcing:
                lag_votes[lag].append(_diffs(tr, _nwm_flow(forcing[v], seg), gaged)["ungaged_median"])
    lag_med = {k: float(np.median(v)) for k, v in lag_votes.items() if v and None not in v}
    best = min(lag_med, key=lag_med.get) if lag_med else 0

    rows = []
    for t in times:
        r = _diffs(tr_flow(t), _nwm_flow(forcing[t], seg), gaged)
        r["time"] = str(t)
        rows.append(r)
    um = [r["ungaged_median"] for r in rows if r["ungaged_median"] is not None]
    tot = [r["total_ratio"] for r in rows if r["total_ratio"] is not None]
    gm = [r["gaged_median"] for r in rows if r["gaged_median"] is not None]
    worst_u = max(um) if um else None
    med_u = float(np.median(um)) if um else None
    med_t = float(np.median(tot)) if tot else None
    status = "ok"
    if med_u is None:
        status = "warn"
    elif med_u > NWM_UNGAGED_FAIL or (med_t is not None and abs(med_t - 1) > NWM_TOTAL_FAIL) or best != 0:
        status = "fail"
    note = (f"{len(rows)} times {times[0]} .. {times[-1]}; ungaged reaches (NWM > {NWM_MIN_FLOW:g} m³/s): "
            f"median rel diff {np.median(um) * 100:.1f} % (worst time {worst_u * 100:.1f} %)" if um else "no comparable reaches")
    if gm:
        note += f"; gaged median {np.median(gm) * 100:.1f} %"
    if tot:
        note += f"; total flow ratio median {med_t:.3f} ({min(tot):.3f}..{max(tot):.3f})"
    note += f"; best lag {best:+d} h" + (" (TIME SHIFT)" if best != 0 else "")
    return [check("vs NWM", status, note, best_lag_h=best, lag_medians=lag_med, samples=rows)]


def da(d):
    f = d / "da/troute_da.feather"
    if not f.exists():
        return [check("DA feather", "warn", "no da/troute_da.feather")]
    df = pd.read_feather(f)
    vals = df.select_dtypes("number")
    n_obs = int(vals.notna().sum().sum())
    per_gage = vals.notna().mean(axis=1)
    none = int((per_gage == 0).sum())
    status = "fail" if n_obs == 0 else ("warn" if none > len(df) * 0.5 else "ok")
    return [check("DA feather", status,
                  f"{len(df)} gages x {vals.shape[1]} times; {n_obs / max(vals.size, 1) * 100:.1f} % observed; "
                  f"median gage coverage {per_gage.median() * 100:.0f} %; {none} gage(s) with no observation",
                  gages=len(df), times=int(vals.shape[1]), observed=n_obs, no_obs_gages=none)]


def explain_negative_flow(d, checks):
    """Negative flow at a DA gage segment whose USGS observations are negative too
    (flow reversal at regulated or tidal sites) is nudging copying the data, not the model."""
    flow = next((c for c in checks if c["check"] == "flow" and c.get("neg_segments")), None)
    f = d / "da/troute_da.feather"
    if not flow or not f.exists():
        return
    obs = pd.read_feather(f)
    obs.index = obs.index.astype(np.int64)
    neg_obs = set(obs.index[(obs.select_dtypes("number") < 0).any(axis=1)])
    worst = [k for k, _ in flow["worst_neg"]]
    explained = [k for k in worst if k in neg_obs]
    flow["neg_obs_gages"] = explained
    if explained:
        flow["note"] += (f"; {len(explained)} of these {len(worst)} are DA gages whose USGS observations "
                         "are negative too (nudging copies them)")


def restart(d, segments):
    """Initial state (restart/troute_restart.nc, CONUS) on the run's own segments."""
    f = d / "restart/troute_restart.nc"
    if not f.exists():
        return [check("restart", "warn", "no restart/troute_restart.nc")]
    with xr.open_dataset(f) as ds:
        links = ds["links"].values.astype(np.int64)
        keep = np.isin(links, segments) if segments is not None else np.ones(len(links), bool)
        q = ds["qlink1"].values[keep] if "qlink1" in ds else np.array([])
        h = ds["hlink"].values[keep] if "hlink" in ds else np.array([])
    n = int(keep.sum())
    missing = len(segments) - n if segments is not None else 0
    nan = int(np.isnan(q).sum() + np.isnan(h).sum())
    zero = int((q == 0).sum())
    status = "fail" if nan or missing else "ok"
    return [check("restart (initial state)", status,
                  f"{n} of the run's segments ({len(links)} CONUS links); missing {missing}; NaN {nan}; "
                  f"{zero} start at zero flow ({zero / max(n, 1) * 100:.1f} %)",
                  links=n, conus_links=int(len(links)), missing=missing, nan=nan, zero_flow=zero)]


def main():
    batch = Path(sys.argv[1]).resolve()
    meta = json.loads((batch / "batch.json").read_text())
    rh = str(meta["case"].get("run_hours") or "")
    run_hours = int(rh) if rh.isdigit() else None
    owner = batch.stat()
    n = 0
    for rdir in sorted(batch.glob("runs/*/*/r*")):
        d = rdir / "data"
        if not (d / "outputs/troute").is_dir():
            continue
        out_checks, segments = outputs(d, run_hours)
        explain_negative_flow(d, out_checks)
        checks = out_checks + da(d) + restart(d, segments) + vs_nwm(d, segments)
        out = rdir / "health.json"
        out.write_text(json.dumps(checks, indent=1, default=str))
        try:  # run as root in the container: hand the file to the batch's owner
            os.chown(out, owner.st_uid, owner.st_gid)
        except OSError:
            pass
        worst = max(checks, key=lambda c: ["ok", "warn", "fail"].index(c["status"]))["status"]
        print(f"{rdir.relative_to(batch)}: {worst} ({sum(c['status'] != 'ok' for c in checks)} not ok)")
        n += 1
    if not n:
        print("no runs with kept t-route output (KEEP=none, or t-route not run)")


if __name__ == "__main__":
    main()
