
"""
Downloads one CSV file per OSM data source defined in config.py.
"""

import os
import sys
import json
import datetime

import pandas as pd
import osmnx as ox

from config import pdict

KEEP = [
    "name",
    "cuisine",
    "brand",
    "operator",
    "access",
    "opening_hours",
    "wheelchair",
    "addr:postcode"
]


def download_source(label, cfg):

    """Download OSM objects and save them as CSV."""

    print("Downloading:", label, cfg["tags"])

    # 1. Download data from OpenStreetMap
    gdf = ox.features_from_place(
        "Berlin, Germany",
        tags=cfg["tags"]
    )

    # 2. Convert index into normal columns
    gdf = gdf.reset_index()

    gdf = gdf.rename(columns={
        gdf.columns[0]: "osm_type",
        gdf.columns[1]: "osm_id"
    })

    # 3. Convert geometries to a metric coordinate system
    gdf_metric = gdf.to_crs(pdict["crs_metric"])

    # 4. Calculate centroid of every object
    centroids = gdf_metric.geometry.centroid

    # 5. Convert centroids back to latitude/longitude
    centroids = centroids.to_crs(pdict["crs_geo"])

    gdf["lat"] = centroids.y
    gdf["lon"] = centroids.x

    # 6. Add missing columns
    required_columns = list(dict.fromkeys(
        KEEP + [cfg["subcat"]]
    ))

    for col in required_columns:
        if col not in gdf.columns:
            gdf[col] = pd.NA

    if "name" not in gdf.columns:
        gdf["name"] = pd.NA

    # 7. Select required columns
    columns = list(dict.fromkeys(
        ["osm_type", "osm_id", "name", "lat", "lon"] + KEEP
    ))

    df = pd.DataFrame(gdf[columns])

    # 8. Remove duplicate OSM objects
    df = df.drop_duplicates(
        subset=["osm_type", "osm_id"]
    )

    # 9. Create datasets folder if necessary
    os.makedirs("datasets", exist_ok=True)

    # 10. Save CSV file
    output_path = "datasets/" + cfg["file"]

    df.to_csv(
        output_path,
        sep=";",
        index=False,
        encoding="utf-8"
    )

    print(f"Saved {len(df)} objects to {output_path}")


def write_info(label):

    """Save download date for each source."""

    path = "datasets/" + pdict["file_info"]

    info = {}

    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            info = json.load(f)

    info[label] = datetime.date.today().isoformat()

    with open(path, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)


if __name__ == "__main__":

    labels = sys.argv[1:] or list(pdict["sources"].keys())

    for label in labels:

        if label not in pdict["sources"]:
            print(f"Unknown data source: {label}")
            continue

        if "combine" in pdict["sources"][label]:
            print("Skipped (built from other sources):", label)
            continue

        download_source(label, pdict["sources"][label])

        write_info(label)
