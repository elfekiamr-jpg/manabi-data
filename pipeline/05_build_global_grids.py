"""
05_build_global_grids.py

Builds the files the app reads, from the earlier exports:

  cn_<lat0>_<lon0>.npz   from the GeoTIFF tiles that 04_export_cn_grid_gee.py
                         put in Drive (ocean-only tiles are skipped)
  pxr_grid.npz           from the PXR-4 NetCDF file (a, alpha, b, beta)

Then upload ALL resulting files as assets of one release (tag: grids-v1)
in the public manabi-data repo. GitHub's web UI takes up to ~100 files per
drag-and-drop, so upload in batches, or use the gh command shown at the end.

RUN (Colab)
    from google.colab import drive; drive.mount('/content/drive')
    !pip install -q rasterio xarray netcdf4 numpy
    %run 05_build_global_grids.py cn  /content/drive/MyDrive/manabi_cn_tiles  /content/grids
    %run 05_build_global_grids.py pxr /content/PXR4.nc  /content/grids
"""
import glob
import os
import re
import sys

import numpy as np

TILE = 10
STEP = 0.01
N = int(round(TILE / STEP))


def build_cn(src_dir, out_dir):
    import rasterio
    os.makedirs(out_dir, exist_ok=True)
    kept = skipped = 0
    for path in sorted(glob.glob(os.path.join(src_dir, "manabi_cn_*.tif"))):
        m = re.search(r"manabi_cn_([NS])(\d+)_([EW])(\d+)", os.path.basename(path))
        if not m:
            continue
        lat0 = int(m.group(2)) * (-1 if m.group(1) == "S" else 1)
        lon0 = int(m.group(4)) * (-1 if m.group(3) == "W" else 1)
        with rasterio.open(path) as ds:
            arr = ds.read()                      # (bands, rows, cols), order: dry, avg, wet
        # Earth Engine writes N+1 rows/cols (it includes the pixel on the far edge of the
        # 10-degree box). The grid starts at the NW corner, so keep the first N.
        if arr.shape[0] >= 3 and arr.shape[1] in (N, N + 1) and arr.shape[2] in (N, N + 1):
            arr = arr[:, :N, :N]
        if arr.shape[0] < 3 or arr.shape[1] != N or arr.shape[2] != N:
            print("skip (unexpected shape)", path, arr.shape)
            skipped += 1
            continue
        if not arr[1].any():                      # no land in this tile
            skipped += 1
            continue
        name = f"cn_{lat0:+03d}_{lon0:+04d}.npz"
        np.savez_compressed(os.path.join(out_dir, name),
                            dry=arr[0].astype(np.uint8), avg=arr[1].astype(np.uint8),
                            wet=arr[2].astype(np.uint8))
        kept += 1
    total = sum(os.path.getsize(f) for f in glob.glob(os.path.join(out_dir, "cn_*.npz"))) / 1e6
    print(f"{kept} land tiles written, {skipped} skipped, {total:.0f} MB total")


def _find(ds, candidates):
    low = {k.lower(): k for k in list(ds.data_vars) + list(ds.coords)}
    for c in candidates:
        if c in low:
            return low[c]
    return None


def build_pxr(nc_path, out_dir):
    import xarray as xr
    os.makedirs(out_dir, exist_ok=True)
    ds = xr.open_dataset(nc_path)
    print("variables:", list(ds.data_vars), "coords:", list(ds.coords))
    names = {k: _find(ds, [k, k.upper(), f"pxr_{k}", f"pxr4_{k}"]) for k in ("a", "alpha", "b", "beta")}
    lat_n = _find(ds, ["lat", "latitude", "y"])
    lon_n = _find(ds, ["lon", "longitude", "x"])
    missing = [k for k, v in names.items() if v is None] + ([] if lat_n else ["lat"]) + ([] if lon_n else ["lon"])
    if missing:
        raise SystemExit(f"Could not find {missing}. Edit the candidate names in _find() calls above "
                         "to match the variable list printed.")
    lat = ds[lat_n].values.astype(float)
    lon = ds[lon_n].values.astype(float)
    lon = np.where(lon > 180, lon - 360, lon)
    out = {}
    for k, v in names.items():
        da = ds[v].squeeze()
        arr = da.transpose(lat_n, lon_n).values.astype(np.float32) if {lat_n, lon_n} <= set(da.dims) else da.values
        out[k] = arr
    lat_order = np.argsort(lat)
    lon_order = np.argsort(lon)
    for k in out:
        out[k] = out[k][np.ix_(lat_order, lon_order)]
    np.savez_compressed(os.path.join(out_dir, "pxr_grid.npz"), lat=lat[lat_order].astype(np.float32),
                        lon=lon[lon_order].astype(np.float32), **out)
    print("pxr_grid.npz written:", out["a"].shape, "lat", lat.min(), lat.max(), "lon", lon.min(), lon.max())


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] not in ("cn", "pxr"):
        print(__doc__)
        sys.exit(1)
    (build_cn if sys.argv[1] == "cn" else build_pxr)(sys.argv[2], sys.argv[3])
    print("\nUpload everything in the output folder to a release tagged grids-v1, e.g.:\n"
          "  gh release create grids-v1 /content/grids/* --repo elfekiamr-jpg/manabi-data")
