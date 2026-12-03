# manabi-data

Public data and build scripts behind **Manabi**, a global watershed delineation and hydrology web app.
The app itself (analysis, reports, billing) is a separate private repository. Everything here is open so
the data can be checked and reused under the licences below.

## What is here

| Path | Content |
|---|---|
| `data/` | Licence for the data (ODbL 1.0). |
| Release `egypt-v1` | Egypt per-catchment table (MERIT-Basins catchments joined with curve numbers and design-rainfall parameters). This is the public derivative required by ODbL. |
| `pipeline/` | Scripts and the Colab notebook that build the grids and tables |
| Release `grids-v1` | `cn_<lat>_<lon>.npz` curve-number tiles (10 x 10 deg, 0.01 deg cells) and `pxr_grid.npz` (design-rainfall parameters) |
| Release `climate-v1` | `climate_change_factors.parquet` (rainfall change factors, SSP2-4.5 and SSP5-8.5, three periods) |

## Data sources and attribution

- **GCN250** curve numbers: Jaafar, H.H., Ahmad, F.A. & El Beyrouthy, N. (2019). GCN250, new curve number dataset for
  hydrologic modeling worldwide. *Scientific Data* 6, 249. Licence: CC BY 4.0.
- **PXR-4** design-rainfall parameters: Courty, L.G., Wilby, R.L., Hillier, J.K. & Slater, L.J. (2019). Intensity-duration-frequency
  curves at the global scale. *Environmental Research Letters* 14, 084045. Licence: ODbL 1.0. The grid in this repository is a
  derived database and is shared under ODbL 1.0.
- **NEX-GDDP-CMIP6** climate-change factors: Thrasher, B. et al. (2022). NASA Global Daily Downscaled Projections, CMIP6.
  *Scientific Data* 9, 262. Licence: CC0. Factors are model-ensemble ratios computed from this dataset.
- **MERIT-Basins / MERIT-Hydro**: Lin, P. et al. (2019, 2021). Licence: ODbL 1.0 (used) or CC BY-NC 4.0. The Egypt table
  (release `egypt-v1`) contains MERIT-Basins catchment geometry and is shared under ODbL 1.0.
- Used at request time by the app (not stored here): SRTM, ASTER GDEM and Mapzen elevation via OpenTopoData; NASA POWER climatology.

## Limits

Curve numbers are ~1.1 km averages, so very small basins are approximate. PXR-4 is a ~31 km reanalysis-based product and
understates short convective bursts in drylands. Climate-change factors are daily-scale and ~28 km. Results are for screening
and preliminary design, not a substitute for site-specific engineering judgement.

## Rebuilding

Open `pipeline/Manabi_Global_Data_Builder.ipynb` in Google Colab and follow the steps (needs a Google Earth Engine project).
