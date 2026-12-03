# Manabi global — enriched catchment pipeline

Two scripts, run once per region (or globally once you're ready), to
build the data your runtime API reads. No external API calls happen
at request time — everything's precomputed and joined onto your
existing MERIT-Basins catchments.

## Run order

1. **`01_export_curve_numbers_gee.py`**
   Uploads nothing itself — you upload your catchment shapefile to
   Earth Engine once via the `earthengine` CLI (instructions in the
   script's docstring), then this script kicks off a server-side
   zonal-stats job (GCN250 curve numbers × your catchments) and
   exports the result CSV to Google Drive. Async — check
   https://code.earthengine.google.com/tasks for completion.

2. **`02_join_idf_and_finalize.py`**
   Downloads the CSV from Drive, joins it plus a local IDF raster
   (PXR-4, links in the script) onto your
   original catchment geometries, and writes one Parquet file:
   `enriched_catchments_<region>.parquet` — geometry, upstream area,
   CN_dry/avg/wet, IDF params, ready for your Flask API to load
   directly.

Run per-region first (Egypt, KSA) to validate the join logic and
catch ID-mismatch issues cheaply, then scale to full-globe exports.

## Runtime use (sketch, for when you build the API endpoint)

```
pour point → snap to catchment → traverse upstream (existing logic)
  → basin = union of included catchments
  → area = sum(upstream_area)
  → CN or C = area-weighted mean of CN_avg (or dry/wet per user toggle)
  → Tc = Kirpich(flow path length, slope)  # from your DEM, no dataset needed
  → I = evaluate IDF params at basin outlet, duration = Tc, for chosen return period
  → basin ≤ ~80 ha → Q = C × I × A        (Rational Method)
     basin  > ~80 ha → NRCS-CN + unit hydrograph, using CN directly
```

## Licensing reminder

- GCN250: CC BY 4.0. Attribute Jaafar, Ahmad & El Beyrouthy (2019), Scientific Data 6, 249.
- PXR-4 (design rainfall): ODbL 1.0. Attribute Courty, Wilby, Hillier & Slater (2019), Environmental Research
  Letters 14, 084045. The derived grid is shared under ODbL in this public repo.
- NEX-GDDP-CMIP6 (climate-change factors): CC0. Cite Thrasher et al. (2022), Scientific Data 9, 262.
- MERIT-Basins: dual CC-BY-NC / ODbL. Using ODbL means the enriched catchment table (`data/`) must be public, which it is.
  The API, UI and paid features stay proprietary in a private repository.
- BURGER is not freely downloadable and is not used.
