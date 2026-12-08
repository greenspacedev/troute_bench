"""Compare two runs' t-route outputs bit for bit after sorting by feature_id (NaN == NaN).
Use across chunk sizes, which may write segments in a different order."""
import sys
from pathlib import Path

import netCDF4
import numpy as np


def load(path):
    with netCDF4.Dataset(path) as f:
        f.set_auto_maskandscale(False)
        order = np.argsort(f["feature_id"][:], kind="stable")
        out = {}
        for name, v in f.variables.items():
            data = v[:]
            if "feature_id" in v.dimensions:
                data = np.take(data, order, axis=v.dimensions.index("feature_id"))
            out[name] = data
    return out


a, b = (Path(p) / "outputs/troute" for p in sys.argv[1:3])
fa, fb = sorted(x.name for x in a.glob("*.nc")), sorted(x.name for x in b.glob("*.nc"))
assert fa == fb and fa, f"file lists differ or empty: {fa} vs {fb}"
bad = 0
for name in fa:
    x, y = load(a / name), load(b / name)
    assert set(x) == set(y), "variables differ"
    for v in sorted(x):
        p, q = x[v], y[v]
        same = p.shape == q.shape and p.dtype == q.dtype and (
            np.array_equal(p, q) if p.dtype == object else p.tobytes() == q.tobytes())
        if not same:
            bad += 1
            extra = ""
            if p.shape == q.shape and p.dtype.kind == "f":
                d = np.abs(p - q)
                extra = f"  max |diff| {np.nanmax(d):.3g}, {int((d > 0).sum())} values"
            print(f"{name}  {v}: DIFFERENT{extra}")
print(f"{len(fa)} file(s) compared")
print("RESULT:", "all identical" if not bad else f"{bad} variable(s) differ")
sys.exit(1 if bad else 0)
