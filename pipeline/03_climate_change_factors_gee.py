"""
03_climate_change_factors_gee.py

Builds climate_change_factors.parquet: how much the design (annual-maximum
daily) rainfall and the mean annual rainfall change in the future, on the
0.25 degree NEX-GDDP-CMIP6 grid, for SSP2-4.5 and SSP5-8.5 and three periods.

Source: NASA NEX-GDDP-CMIP6 (Earth Engine: NASA/GDDP-CMIP6), CC0 licence,
34 CMIP6 models. Cite: Thrasher et al. (2022), Scientific Data 9, 262.

What is computed, per model m, scenario s and period p:
    rx_ratio  = mean over years of [annual max of daily pr] (future p)
                / the same for the 1985-2014 historical run
    pav_ratio = mean annual total pr (future p) / mean annual total (1985-2014)
Then across models:
    rx_{s}_{p}_p10 / _p50 / _p90   (10th, median, 90th percentile of rx_ratio)
    pav_{s}_{p}                    (median of pav_ratio)

Output columns: lon, lat, then the 24 band columns above. This is exactly
what climate.py reads.

HOW TO RUN (Colab, same project as the GCN250 step)
    !pip install -q earthengine-api pandas pyarrow
    import ee; ee.Authenticate(); ee.Initialize(project="exalted-shape-468617-v8")
    # 1. start the two Drive exports (one per scenario), then wait for them at
    #    https://code.earthengine.google.com/tasks  (minutes to an hour)
    %run 03_climate_change_factors_gee.py export          # whole world, 24 tiles x 2 scenarios
    # 2. when both CSVs are in Drive/manabi_climate, build the parquet
    %run 03_climate_change_factors_gee.py build

Then upload climate_change_factors.parquet as a release asset (tag climate-v1)
in the public manabi-data repo. It is small (a few MB), so the GitHub web
upload also works.

Edit REGION to cover the area you serve. Global is possible but should be
done in tiles (e.g. 30 x 60 degree boxes) to stay within Earth Engine limits.
"""
import sys

import ee

PROJECT = "exalted-shape-468617-v8"
# The world is exported in tiles (lon_min, lat_min, lon_max, lat_max), 60 x ~36 degrees,
# covering 60S-85N. To test on one area first, run:  %run 03_climate_change_factors_gee.py export 24 20 40 34
LON_EDGES = list(range(-180, 181, 60))
LAT_EDGES = [-60.0, -23.75, 12.5, 48.75, 85.0]
TILES = [(lo, la, lo + 60, LAT_EDGES[i + 1])
         for lo in LON_EDGES[:-1] for i, la in enumerate(LAT_EDGES[:-1])]
DRIVE_FOLDER = "manabi_climate"

BASELINE = (1985, 2014)
PERIODS = {"near": (2021, 2040), "mid": (2041, 2060), "far": (2081, 2100)}
SCENARIOS = ["ssp245", "ssp585"]
MODELS = [
    "ACCESS-CM2", "ACCESS-ESM1-5", "BCC-CSM2-MR", "CESM2", "CESM2-WACCM", "CMCC-CM2-SR5",
    "CMCC-ESM2", "CNRM-CM6-1", "CNRM-ESM2-1", "CanESM5", "EC-Earth3", "EC-Earth3-Veg-LR",
    "FGOALS-g3", "GFDL-CM4", "GFDL-ESM4", "GISS-E2-1-G", "HadGEM3-GC31-LL", "HadGEM3-GC31-MM",
    "IITM-ESM", "INM-CM4-8", "INM-CM5-0", "IPSL-CM6A-LR", "KACE-1-0-G", "KIOST-ESM",
    "MIROC-ES2L", "MIROC6", "MPI-ESM1-2-HR", "MPI-ESM1-2-LR", "MRI-ESM2-0", "NESM3",
    "NorESM2-LM", "NorESM2-MM", "TaiESM1", "UKESM1-0-LL",
]
MIN_HIST_PR = 1e-6          # kg m-2 s-1 (~0.09 mm/day): below this a ratio is meaningless
RATIO_CLAMP = (0.3, 3.0)

_COL = None


def col():
    global _COL
    if _COL is None:
        _COL = ee.ImageCollection("NASA/GDDP-CMIP6").select("pr")
    return _COL


def has_data(model, scenario, year):
    n = (col().filter(ee.Filter.eq("model", model)).filter(ee.Filter.eq("scenario", scenario))
         .filterDate(f"{year}-01-01", f"{year}-01-31").size().getInfo())
    return n > 0


def period_stats(model, scenario, y0, y1):
    """(mean annual max daily pr, mean annual total pr) for one model/scenario/period."""
    base = col().filter(ee.Filter.eq("model", model)).filter(ee.Filter.eq("scenario", scenario))

    def per_year(y):
        y = ee.Number(y)
        yr = base.filterDate(ee.Date.fromYMD(y, 1, 1), ee.Date.fromYMD(y.add(1), 1, 1))
        return ee.Image.cat(yr.max().rename("rx"), yr.sum().rename("tot"))

    yearly = ee.ImageCollection.fromImages(ee.List.sequence(y0, y1).map(per_year))
    return yearly.mean()


def scenario_image(scenario):
    usable = [m for m in MODELS if has_data(m, "historical", BASELINE[0])
              and has_data(m, scenario, PERIODS["near"][0])]
    print(f"{scenario}: {len(usable)} of {len(MODELS)} models usable")
    bands = []
    for pname, (y0, y1) in PERIODS.items():
        rx_ratios, pav_ratios = [], []
        for m in usable:
            hist = period_stats(m, "historical", *BASELINE)
            fut = period_stats(m, scenario, y0, y1)
            ok = hist.select("rx").gt(MIN_HIST_PR)
            rx = fut.select("rx").divide(hist.select("rx")).updateMask(ok).clamp(*RATIO_CLAMP)
            pv = fut.select("tot").divide(hist.select("tot")).updateMask(ok).clamp(*RATIO_CLAMP)
            rx_ratios.append(rx.rename("v"))
            pav_ratios.append(pv.rename("v"))
        rx_col = ee.ImageCollection.fromImages(rx_ratios)
        pq = rx_col.reduce(ee.Reducer.percentile([10, 50, 90]))
        bands += [
            pq.select("v_p10").rename(f"rx_{scenario}_{pname}_p10"),
            pq.select("v_p50").rename(f"rx_{scenario}_{pname}_p50"),
            pq.select("v_p90").rename(f"rx_{scenario}_{pname}_p90"),
            ee.ImageCollection.fromImages(pav_ratios).median().rename(f"pav_{scenario}_{pname}"),
        ]
    return ee.Image.cat(bands), len(usable)


def export(tiles=None):
    ee.Initialize(project=PROJECT)
    proj = col().first().projection()
    tiles = tiles or TILES
    for scenario in SCENARIOS:
        img, n = scenario_image(scenario)           # built once, sampled per tile
        img = img.addBands(ee.Image.pixelLonLat())  # adds 'longitude' and 'latitude'
        for k, (x0, y0, x1, y1) in enumerate(tiles):
            region = ee.Geometry.Rectangle([x0, y0, x1, y1], geodesic=False)
            pts = img.sample(region=region, projection=proj, scale=proj.nominalScale(),
                             geometries=False, tileScale=4)
            ee.batch.Export.table.toDrive(
                collection=pts, description=f"manabi_climate_{scenario}_t{k:02d}",
                folder=DRIVE_FOLDER, fileFormat="CSV").start()
        print(f"Started {len(tiles)} tile exports for {scenario} ({n} models). "
              "Watch: https://code.earthengine.google.com/tasks")


def retry(parts=2, tile_scale=16, first=4, last=19):
    """Re-run tiles that failed with 'out of memory': split each failed tile into parts x parts
    smaller boxes and use a higher tileScale. File names stay manabi_climate_<scn>_t*.csv so
    build() picks them up (duplicate cells at tile edges are dropped)."""
    ee.Initialize(project=PROJECT)
    proj = col().first().projection()
    for scenario in SCENARIOS:
        img, n = scenario_image(scenario)
        img = img.addBands(ee.Image.pixelLonLat())
        count = 0
        for k in range(first, last + 1):
            x0, y0, x1, y1 = TILES[k]
            dx, dy = (x1 - x0) / parts, (y1 - y0) / parts
            for i in range(parts):
                for j in range(parts):
                    region = ee.Geometry.Rectangle(
                        [x0 + i * dx, y0 + j * dy, x0 + (i + 1) * dx, y0 + (j + 1) * dy], geodesic=False)
                    pts = img.sample(region=region, projection=proj, scale=proj.nominalScale(),
                                     geometries=False, tileScale=tile_scale)
                    ee.batch.Export.table.toDrive(
                        collection=pts, description=f"manabi_climate_{scenario}_t{k:02d}s{i}{j}",
                        folder=DRIVE_FOLDER, fileFormat="CSV").start()
                    count += 1
        print(f"Started {count} smaller retry exports for {scenario} ({n} models).")


def build(folder="/content/drive/MyDrive/manabi_climate", out="climate_change_factors.parquet"):
    """Merge the per-scenario CSVs from Drive into one parquet."""
    import glob
    import pandas as pd
    merged = None
    for scenario in SCENARIOS:
        files = sorted(glob.glob(f"{folder}/manabi_climate_{scenario}_t*.csv"))
        parts = []
        for f in files:
            try:
                parts.append(pd.read_csv(f))
            except pd.errors.EmptyDataError:   # all-ocean tile: Earth Engine writes an empty file
                print("skip empty tile", f)
        if not parts:
            raise SystemExit(f"No CSV tiles found for {scenario} in {folder}")
        df = pd.concat(parts, ignore_index=True)
        df = df.rename(columns={"longitude": "lon", "latitude": "lat"}).drop(
            columns=[c for c in df.columns if c in ("system:index", ".geo")])
        df["lon"] = df["lon"].round(4)
        df["lat"] = df["lat"].round(4)
        df = df.drop_duplicates(subset=["lon", "lat"])      # tile edges
        merged = df if merged is None else merged.merge(df, on=["lon", "lat"], how="outer")
    for c in merged.columns:
        if c not in ("lon", "lat"):
            merged[c] = merged[c].astype("float32")
    # GDDP longitudes may be 0-360; the app uses -180..180
    merged.loc[merged["lon"] > 180, "lon"] -= 360
    merged.to_parquet(out, index=False)
    print(f"Wrote {out}: {len(merged):,} cells, {len(merged.columns) - 2} factor columns")


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else ""
    if stage == "export":
        box = [float(a) for a in sys.argv[2:6]]
        export([tuple(box)] if len(box) == 4 else None)
    elif stage == "retry":
        retry(*[int(a) for a in sys.argv[2:4]])
    elif stage == "build":
        build()
    else:
        print("usage: 03_climate_change_factors_gee.py export | retry | build")
