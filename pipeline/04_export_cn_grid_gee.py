"""
04_export_cn_grid_gee.py

Exports the GCN250 curve numbers (dry / average / wet) as a global grid of
10 x 10 degree tiles at 0.01 degree (~1.1 km), averaged from the native
250 m data, to Google Drive. 05_build_global_grids.py turns them into the
small .npz tiles the app reads (globaldata.py).

GCN250: Jaafar, Ahmad & El Beyrouthy (2019), Scientific Data 6, 249, CC BY 4.0.

RUN (Colab, same project as before)
    !pip install -q earthengine-api
    import ee; ee.Authenticate(); ee.Initialize(project="exalted-shape-468617-v8")
    %run 04_export_cn_grid_gee.py            # starts ~500 small tasks (ocean tiles finish instantly)
Watch https://code.earthengine.google.com/tasks . Expect 30-90 minutes in total.
Tiles land in Drive/manabi_cn_tiles. Test on one tile first:
    %run 04_export_cn_grid_gee.py 20 30      # lat0=20, lon0=30 (Nile delta / Sinai area)
"""
import sys

import ee

PROJECT = "exalted-shape-468617-v8"
STEP = 0.01          # degrees per cell; must match TILE_STEP in globaldata.py
TILE = 10            # degrees per tile
LAT_RANGE = (-60, 80)    # tile south edges from -60 to 70; covers 60S-80N (+ coast beyond)
LON_RANGE = (-180, 180)
DRIVE_FOLDER = "manabi_cn_tiles"
ASSETS = {
    "dry": "users/jaafarhadi/GCN250/GCN250Dry",
    "avg": "users/jaafarhadi/GCN250/GCN250Average",
    "wet": "users/jaafarhadi/GCN250/GCN250Wet",
}


def tile_label(lat0, lon0):
    # Earth Engine task names may not contain '+' or '-', so use N/S/E/W
    return (f"manabi_cn_{'S' if lat0 < 0 else 'N'}{abs(lat0):02d}"
            f"_{'W' if lon0 < 0 else 'E'}{abs(lon0):03d}")


def build_image():
    bands = [ee.Image(a).rename(k) for k, a in ASSETS.items()]
    stack = ee.Image.cat(bands)
    return stack


def export_tile(stack, lat0, lon0):
    region = ee.Geometry.Rectangle([lon0, lat0, lon0 + TILE, lat0 + TILE], geodesic=False)
    transform = [STEP, 0, lon0, 0, -STEP, lat0 + TILE]
    img = (stack.reduceResolution(reducer=ee.Reducer.mean(), maxPixels=1024)
           .reproject(crs="EPSG:4326", crsTransform=transform)
           .round().unmask(0).toUint8().clip(region))
    task = ee.batch.Export.image.toDrive(
        image=img, description=tile_label(lat0, lon0), folder=DRIVE_FOLDER,
        region=region, crs="EPSG:4326", crsTransform=transform, maxPixels=1e9,
        fileFormat="GeoTIFF")
    task.start()


def main(only=None):
    ee.Initialize(project=PROJECT)
    stack = build_image()
    if only:
        export_tile(stack, *only)
        print("started", tile_label(*only))
        return
    n = 0
    for lat0 in range(LAT_RANGE[0], LAT_RANGE[1], TILE):
        for lon0 in range(LON_RANGE[0], LON_RANGE[1], TILE):
            export_tile(stack, lat0, lon0)
            n += 1
    print(f"Started {n} export tasks. Watch https://code.earthengine.google.com/tasks")


if __name__ == "__main__":
    args = [int(a) for a in sys.argv[1:3]]
    main(tuple(args) if len(args) == 2 else None)
