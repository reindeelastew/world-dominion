# GBLU data preparation

This project keeps the original 30 m GBLU files out of the browser. The conversion script creates a global 0.1-degree categorical raster for the game.

## Source

Use the official GBLU v1.1 raster dataset:
https://zenodo.org/records/14874265

The source is distributed as latitude-band ZIP files containing GeoTIFF tiles. Download the raster ZIP files and extract them into one folder. Do not put the original multi-gigabyte archives in this GitHub repository.

## Convert

Python 3.10+ is recommended.

```bash
python -m pip install rasterio numpy pillow
python tools/prepare_gblu.py /path/to/extracted_gblu --output-dir gblu_output
```

For a quick smoke test on a small subset:

```bash
python tools/prepare_gblu.py /path/to/extracted_gblu --max-tiles 2 --output-dir gblu_test
```

The script produces:

- `gblu_0.1deg.png`: 3600 × 1700, 8-bit palette-index raster. Pixel 0 means no data.
- `gblu_legend.json`: maps each nonzero pixel index back to its original GBLU class code.

Categorical data is resampled with nearest-mode aggregation, not bilinear interpolation, so class codes are not blended. The output is EPSG:4326, spanning longitude -180° to 180° and latitude 85°N to 85°S.

## Important

- The script is a conversion pipeline; it does not include the GBLU source data.
- Run it on a computer with enough free storage and memory. The source archive is several gigabytes.
- Inspect the generated legend and a preview image before connecting it to the game. The game must map the actual GBLU class codes to terrain categories; do not assume that a numeric code directly means “plain”, “plateau”, or “mountain”.
- Cite the GBLU authors and dataset when distributing derived data. Check the source record for the current license and attribution requirements.


## Inspect the source before conversion

Open the [GBLU inspection notebook in Google Colab](https://colab.research.google.com/github/reindeelastew/world-dominion/blob/main/tools/inspect_gblu.ipynb) and run its cells from top to bottom. It downloads only the smallest ZIP archive from the Zenodo record, extracts it, and reports the actual GeoTIFF CRS, bounds, NoData value, and sample class codes. Use those results to validate or adjust the conversion script before attempting the full dataset.
