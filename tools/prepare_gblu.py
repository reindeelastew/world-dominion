#!/usr/bin/env python3
"""Convert extracted GBLU GeoTIFF tiles into a compact 0.1-degree global raster.

Input: a directory containing the extracted GBLU GeoTIFF tiles.
Output:
  gblu_0.1deg.png       3600 x 1700, palette-index raster (0 = no data)
  gblu_legend.json     palette index -> original GBLU class code

Requirements:
  pip install rasterio numpy pillow
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import transform_bounds, reproject

RESOLUTION = 0.1
WIDTH = 3600
HEIGHT = 1700
WEST = -180.0
NORTH = 85.0
TARGET_CRS = "EPSG:4326"
GBLU_SOURCE_NODATA = 255
OUTPUT_NODATA = 0


def destination_window(bounds):
    west, south, east, north = bounds
    west = max(-180.0, west)
    east = min(180.0, east)
    south = max(-85.0, south)
    north = min(85.0, north)
    if west >= east or south >= north:
        return None

    col0 = max(0, int(math.floor((west - WEST) / RESOLUTION)))
    col1 = min(WIDTH, int(math.ceil((east - WEST) / RESOLUTION)))
    row0 = max(0, int(math.floor((NORTH - north) / RESOLUTION)))
    row1 = min(HEIGHT, int(math.ceil((NORTH - south) / RESOLUTION)))
    if col0 >= col1 or row0 >= row1:
        return None

    transform = from_origin(
        WEST + col0 * RESOLUTION,
        NORTH - row0 * RESOLUTION,
        RESOLUTION,
        RESOLUTION,
    )
    return row0, row1, col0, col1, transform


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="Folder containing extracted .tif/.tiff tiles")
    parser.add_argument("--output-dir", type=Path, default=Path("gblu_output"))
    parser.add_argument("--max-tiles", type=int, default=0, help="Optional small test; 0 processes all tiles")
    args = parser.parse_args()

    files = sorted([*args.input_dir.rglob("*.tif"), *args.input_dir.rglob("*.tiff")])
    if not files:
        raise SystemExit("No GeoTIFF files found. Extract the GBLU ZIP files first.")
    if args.max_tiles > 0:
        files = files[:args.max_tiles]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    # Keep original class codes until every tile has been mosaicked.
    mosaic = np.zeros((HEIGHT, WIDTH), dtype=np.uint16)

    processed = 0
    for path in files:
        try:
            with rasterio.open(path) as src:
                if src.count < 1:
                    continue
                # GBLU v1.1 inspection confirmed uint8 GeoTIFFs with 255 as NoData.
                # Fall back to the documented GBLU NoData value if metadata omits it.
                source_nodata = src.nodata
                if source_nodata is None:
                    source_nodata = GBLU_SOURCE_NODATA

                bounds = transform_bounds(src.crs, TARGET_CRS, *src.bounds, densify_pts=21)
                window = destination_window(bounds)
                if window is None:
                    continue
                row0, row1, col0, col1, dst_transform = window
                tile = np.full(
                    (row1 - row0, col1 - col0),
                    OUTPUT_NODATA,
                    dtype=np.uint16,
                )
                reproject(
                    source=rasterio.band(src, 1),
                    destination=tile,
                    src_transform=src.transform,
                    src_crs=src.crs,
                    src_nodata=source_nodata,
                    dst_transform=dst_transform,
                    dst_crs=TARGET_CRS,
                    dst_nodata=OUTPUT_NODATA,
                    resampling=Resampling.mode,
                    num_threads=2,
                )
                valid = tile != OUTPUT_NODATA
                target = mosaic[row0:row1, col0:col1]
                target[valid] = tile[valid]
                processed += 1
                if processed % 25 == 0 or processed == len(files):
                    print(f"Processed {processed}/{len(files)} tiles: {path.name}")
        except Exception as exc:
            print(f"WARNING: skipped {path}: {exc}")

    codes = np.unique(mosaic)
    codes = codes[codes != OUTPUT_NODATA]
    if len(codes) == 0:
        raise SystemExit("No valid class codes were read. Check the GeoTIFF CRS and input files.")
    if len(codes) > 254:
        raise SystemExit(f"Found {len(codes)} class codes; expected at most 254 for an 8-bit PNG.")

    indexed = np.zeros(mosaic.shape, dtype=np.uint8)
    legend = {}
    for index, code in enumerate(codes, start=1):
        indexed[mosaic == code] = index
        legend[str(index)] = int(code)

    image_path = args.output_dir / "gblu_0.1deg.png"
    legend_path = args.output_dir / "gblu_legend.json"
    Image.fromarray(indexed, mode="L").save(image_path, optimize=True)
    legend_path.write_text(
        json.dumps(
            {
                "source": "Global Basic Landform Units (GBLU), version 1.1",
                "source_dtype": "uint8",
                "source_nodata": GBLU_SOURCE_NODATA,
                "resolution_degrees": RESOLUTION,
                "width": WIDTH,
                "height": HEIGHT,
                "bounds": [-180, -85, 180, 85],
                "crs": TARGET_CRS,
                "nodata_index": OUTPUT_NODATA,
                "index_to_gblu_code": legend,
                "processed_tiles": processed,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Created {image_path} ({image_path.stat().st_size / 1024 / 1024:.2f} MiB)")
    print(f"Created {legend_path}")
    print("The PNG stores palette indices, not RGB colors; use the legend to recover GBLU codes.")


if __name__ == "__main__":
    main()
