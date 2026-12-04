import os
import json

import numpy                         as np
import pandas                        as pd
import geopandas                     as gpd
import folium
from folium.plugins                  import HeatMap, MarkerCluster
from branca.colormap                 import LinearColormap
import streamlit                     as st
from streamlit_folium                import st_folium

import core.HelperTools              as ht
import core.chat                     as chat
from config                          import pdict as CFG      # only for CRS and thresholds


# =============================================================================
# 1) Loading
# =============================================================================
@st.cache_data
def load_areas(file, key):
    """Load geographical areas from WKT CSV."""

    # Read CSV
    df = pd.read_csv(
        "datasets/" + file,
        sep=";"
    )

    # Convert WKT geometry into geographical geometry
    geometry = gpd.GeoSeries.from_wkt(df["geometry"])

    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(
        df.drop(columns=["geometry"]),
        geometry=geometry,
        crs=CFG["crs_geo"]
    )

    # Keep only the required area name and geometry
    gdf = gdf[[key, "geometry"]]

    # Merge duplicate areas into one geometry
    gdf = gdf.dissolve(by=key, as_index=False)

    return gdf


@st.cache_data
def load_osm_points(file):
    """Load OSM CSV and convert coordinates into Points."""

    # Read CSV
    df = pd.read_csv(
        "datasets/" + file,
        sep=";",
        dtype={"addr:postcode": "string"}
    )

    # Remove rows without coordinates
    df = df.dropna(subset=["lat", "lon"])

    # Convert longitude and latitude into points
    geometry = gpd.points_from_xy(
        df["lon"],
        df["lat"]
    )

    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(
        df,
        geometry=geometry,
        crs=CFG["crs_geo"]
    )

    return gdf

def load_source_points(label, pdict):
    """Points of one data source. A source with "combine" merges several downloaded files
    and keeps only objects matching its filter, e.g. cuisine=burger (column place_type = origin)."""
    cfg = pdict["sources"][label]
    if "combine" not in cfg:
        return load_osm_points(cfg["file"])
    col, value = cfg["filter"]
    parts = []
    for part in cfg["combine"]:
        g = filter_category(load_osm_points(pdict["sources"][part]["file"]), col, value)
        g["place_type"] = part
        parts.append(g)
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=CFG["crs_geo"])


def source_files(label, pdict):
    """CSV files a source needs (one, or several for a combined source)."""
    cfg = pdict["sources"][label]
    labels = cfg.get("combine", [label])
    return [pdict["sources"][l]["file"] for l in labels]

@st.cache_data
def plz_district(_gdf_plz, _gdf_dis):
    """PLZ -> Bezirk, by the district nearest to the centre of each PLZ (metric CRS)."""
    plz_c = _gdf_plz.to_crs(CFG["crs_metric"])
    plz_c["geometry"] = plz_c.geometry.centroid
    j = gpd.sjoin_nearest(plz_c, _gdf_dis.to_crs(CFG["crs_metric"])[["Bezirk", "geometry"]], how="left")
    j = j[~j.index.duplicated(keep="first")]
    return dict(zip(j["PLZ"], j["Bezirk"]))

@ht.timer
def preprop_resid(dfr):
    """Preprocessing plz_einwohner.csv: only PLZ and residents, only Berlin range"""
    d = dfr.loc[:, ["plz", "einwohner"]].rename(columns={"plz": "PLZ", "einwohner": "Einwohner"})
    return d[(d["PLZ"] > 10000) & (d["PLZ"] < 14200)].reset_index(drop=True)


# =============================================================================
# 2) Spatial join and category filter
# =============================================================================
def assign_area(gdf_points, gdf_areas, key):
    """Assign every point to a PLZ or Bezirk."""

    # Spatial join
    joined = gpd.sjoin(
        gdf_points,
        gdf_areas[[key, "geometry"]],
        how="left",
        predicate="within"
    )

    # Remove duplicate point matches
    joined = joined[
        ~joined.index.duplicated(keep="first")
    ]

    # Remove unnecessary spatial join column
    joined = joined.drop(
        columns=["index_right"],
        errors="ignore"
    )

    return joined


def _split_values(series):
    """'italian;pizza' -> ['italian', 'pizza'] (empty list if missing)"""
    return series.fillna("").astype(str).str.split(";").apply(lambda v: [x.strip() for x in v if x.strip()])


def category_options(gdf, col, n=10):
    """Return the n most frequent values of a multi-valued attribute."""

    if col not in gdf.columns:
        return []

    values = _split_values(gdf[col]).explode()

    return (
        values.dropna()
        .value_counts()
        .head(n)
        .index
        .tolist()
    )


def filter_category(gdf, col, category):
    """Filter objects by the selected category."""

    if category == "All":
        return gdf

    if col not in gdf.columns:
        return gdf.iloc[0:0].copy()

    mask = _split_values(gdf[col]).apply(
        lambda values: category in values
    )

    return gdf[mask].copy()


# =============================================================================
# 3) Indicators
# =============================================================================
def residents_by_area(df_res, gdf_plz, gdf_dis, key):
    """Calculate residents per PLZ or per Bezirk."""

    # Case 1: Population per postal code
    if key == "PLZ":

        result = gdf_plz[[key]].merge(
            df_res[["PLZ", "Einwohner"]],
            on="PLZ",
            how="left"
        )

        result["Einwohner"] = result["Einwohner"].fillna(0)

        return result

    # Case 2: Population per district
    elif key == "Bezirk":

        # Convert polygons into metric CRS
        plz_metric = gdf_plz.to_crs(
            CFG["crs_metric"]
        )

        dis_metric = gdf_dis.to_crs(
            CFG["crs_metric"]
        )

        # Calculate centre of every PLZ
        plz_centres = plz_metric.copy()

        plz_centres["geometry"] = (
            plz_metric.geometry.centroid
        )

        # Find the nearest district for every PLZ centre
        joined = gpd.sjoin_nearest(
            plz_centres,
            dis_metric[["Bezirk", "geometry"]],
            how="left"
        )

        # Attach population to each PLZ
        joined = joined.merge(
            df_res[["PLZ", "Einwohner"]],
            on="PLZ",
            how="left"
        )

        joined["Einwohner"] = joined["Einwohner"].fillna(0)

        # Sum residents per district
        result = (
            joined.groupby("Bezirk", as_index=False)
            ["Einwohner"].sum()
        )

        return result

    else:
        raise ValueError("Unknown area key: " + key)


def aggregate(gdf_points, gdf_areas, key, indicator, residents):
    """Calculate indicators for every geographical area."""

    # 1. Count objects per area
    counts = (
        gdf_points.groupby(key)
        .size()
        .reset_index(name="count")
    )

    # 2. Start from polygons so empty areas remain
    result = gdf_areas[[key, "geometry"]].merge(
        counts,
        on=key,
        how="left"
    )

    # Areas without objects should have count = 0
    result["count"] = result["count"].fillna(0)

    # 3. Calculate area in square kilometres
    metric = result.to_crs(CFG["crs_metric"])

    result["area_km2"] = (
        metric.geometry.area / 1_000_000
    )

    # 4. Attach population
    result = result.merge(
        residents[[key, "Einwohner"]],
        on=key,
        how="left"
    )

    # 5. Calculate selected indicator
    if indicator == "Number":

        result["value"] = result["count"]

    elif indicator == "Number per km2":

        result["value"] = (
            result["count"] / result["area_km2"]
        )

    elif indicator == "Number per 10,000 residents":

        result["value"] = (
            result["count"] / result["Einwohner"] * 10000
        )

        # Suppress rates for areas with too few residents
        result.loc[
            result["Einwohner"] < CFG["min_residents"],
            "value"
        ] = np.nan

    else:
        raise ValueError("Unknown indicator: " + indicator)

    return result


# =============================================================================
# 4) Data quality
# =============================================================================
def quality_report(gdf_points, gdf_areas, subcat=None):
    """Automatic checks of one OSM file. Returns a DataFrame."""

    import pandas as pd
    from scipy.spatial import cKDTree

    total = len(gdf_points)

    if total == 0:
        return pd.DataFrame({
            "Check": ["Number of objects"],
            "Result": [0]
        })

    # 1. Number of objects
    number_objects = total

    # 2. Share without name
    missing_name = (
        gdf_points["name"].isna()
        | gdf_points["name"].astype(str).str.strip().eq("")
    ).sum()

    share_without_name = missing_name / total * 100

    # 3. Share without subcategory
    if subcat and subcat in gdf_points.columns:
        missing_subcat = (
            gdf_points[subcat].isna()
            | gdf_points[subcat].astype(str).str.strip().eq("")
        ).sum()
        share_without_subcat = missing_subcat / total * 100
    else:
        share_without_subcat = None

    # 4. Near-duplicates: same name, within configured distance
    named = gdf_points[
        gdf_points["name"].notna()
        & gdf_points["name"].astype(str).str.strip().ne("")
    ].copy()

    metric = named.to_crs(CFG["crs_metric"])
    near_duplicates = 0

    if len(metric) > 1:
        for name, group in metric.groupby("name"):
            if len(group) < 2:
                continue

            coords = list(zip(group.geometry.x, group.geometry.y))
            tree = cKDTree(coords)

            pairs = tree.query_pairs(r=CFG["dup_distance_m"])
            near_duplicates += len(pairs)

    # 5. Points outside Berlin
    outside_berlin = gdf_points["PLZ"].isna().sum()

    # 6. Implausible coordinates
    lat_min, lat_max = CFG["berlin_lat"]
    lon_min, lon_max = CFG["berlin_lon"]

    plausible = (
        gdf_points["lat"].between(lat_min, lat_max)
        & gdf_points["lon"].between(lon_min, lon_max)
    )

    implausible_coordinates = (~plausible).sum()

    # 7. Postcode consistency
    postcode = gdf_points["addr:postcode"].astype("string").str.strip()
    # Int64 first: if any point has no PLZ the column is float ("13403.0")
    joined_plz = gdf_points["PLZ"].astype("Int64").astype("string").str.strip()

    has_postcode = postcode.notna() & postcode.ne("")
    postcode_count = has_postcode.sum()

    if postcode_count > 0:
        matching_postcodes = (
            postcode[has_postcode] == joined_plz[has_postcode]
        ).sum()

        postcode_match_share = (
            matching_postcodes / postcode_count * 100
        )
    else:
        postcode_match_share = None

    # 8. PLZ areas without any object
    areas_without_objects = (
        len(gdf_areas)
        - gdf_areas["PLZ"].isin(gdf_points["PLZ"].dropna()).sum()
    )

    # Build report
    report = pd.DataFrame({
        "Check": [
            "Number of objects",
            "Share without name (%)",
            "Near-duplicates (same name, within 10 m)",
            "Points outside Berlin",
            "Implausible coordinates",
            "Objects with addr:postcode (%)",
            "Postcode matches spatial join (%)",
            "PLZ areas without objects"
        ],
        "Result": [
            number_objects,
            round(share_without_name, 2),
            near_duplicates,
            int(outside_berlin),
            int(implausible_coordinates),
            round(postcode_count / total * 100, 2),
            round(postcode_match_share, 2) if postcode_match_share is not None else "N/A",
            int(areas_without_objects)
        ]
    })

    if share_without_subcat is not None:
        report.loc[len(report)] = [
            f"Share without {subcat} (%)",
            round(share_without_subcat, 2)
        ]

    return report


# =============================================================================
# 5) Map
# =============================================================================
def make_map(gdf_points, gdf_agg, maptype, key="PLZ",
             colors=("yellow", "red"), caption="Value", count_label="Objects"):

    m = folium.Map(
        location=[52.52, 13.40],
        zoom_start=10,
        tiles="OpenStreetMap"
    )

    # zoom to the areas shown (whole Berlin or one district)
    minx, miny, maxx, maxy = gdf_agg.total_bounds
    m.fit_bounds([[miny, minx], [maxy, maxx]])

    # readable value for the tooltip (NaN -> explanation)
    gdf_agg = gdf_agg.copy()
    gdf_agg["value_txt"] = gdf_agg["value"].apply(
        lambda v: "not shown (too few residents)" if pd.isna(v) else f"{v:,.2f}")

    # MAP 1: CHOROPLETH
    if maptype == "Choropleth":

        valid_values = gdf_agg["value"].dropna()

        if not valid_values.empty:
            vmin = valid_values.min()
            vmax = valid_values.max()

            if vmin == vmax:
                vmax = vmin + 1

            colormap = LinearColormap(
                colors=list(colors),
                vmin=vmin,
                vmax=vmax,
                caption=caption
            )

            def style_function(feature):
                value = feature["properties"].get("value")

                if value is None:
                    return {
                        "fillColor": "lightgrey",
                        "color": "white",
                        "weight": 0.5,
                        "fillOpacity": 0.7
                    }

                return {
                    "fillColor": colormap(value),
                    "color": "white",
                    "weight": 0.5,
                    "fillOpacity": 0.7
                }

            folium.GeoJson(
                gdf_agg.to_json(),
                name="Areas",
                style_function=style_function,
                tooltip=folium.GeoJsonTooltip(
                    fields=[key, "count", "Einwohner", "value_txt"],
                    aliases=["Area:", count_label + ":", "Residents:", caption + ":"],
                    localize=True
                )
            ).add_to(m)

            colormap.add_to(m)

    # MAP 2: HEATMAP
    elif maptype == "Heatmap":

        points = [
            [row.geometry.y, row.geometry.x]
            for _, row in gdf_points.iterrows()
            if row.geometry is not None
        ]

        if points:
            HeatMap(points, radius=12).add_to(m)

    # MAP 3: POINT MAP WITH CLUSTERS
    else:

        cluster = MarkerCluster().add_to(m)
        type_colors = {"Fast food": "#e66101", "Restaurants": "#5e3c99"}

        for _, row in gdf_points.iterrows():

            if row.geometry is None:
                continue

            name = row.get("name", None)
            if pd.isna(name) or not str(name).strip():
                name = "Unnamed object"

            ptype = row.get("place_type", None)
            label = str(name) if pd.isna(ptype) else f"{name} ({ptype})"
            color = type_colors.get(ptype, "#2c7fb8")

            folium.CircleMarker(
                location=[row.geometry.y, row.geometry.x],
                radius=6, color=color, fill=True, fill_color=color, fill_opacity=0.8,
                tooltip=label
            ).add_to(cluster)

    return m


# =============================================================================
# 6) Streamlit app
# =============================================================================
@st.cache_data(show_spinner="Loading data and assigning areas ...")
def prepare_source(label, pdict):
    """Loads one OSM source, assigns PLZ and Bezirk (spatial join) and runs the quality check"""
    cfg = pdict["sources"][label]
    plz = load_areas(pdict["file_plz"], "PLZ")
    dis = load_areas(pdict["file_dis"], "Bezirk")
    pts = load_source_points(label, pdict)
    pts = assign_area(pts, plz, "PLZ")
    pts = assign_area(pts, dis, "Bezirk")
    q_subcat = None if "combine" in cfg else cfg["subcat"]
    return pts, plz, dis, quality_report(pts, plz, q_subcat)


def _download_date(pdict, label):
    path = "datasets/" + pdict["file_info"]
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            info = json.load(f)
        labels = pdict["sources"][label].get("combine", [label])
        dates = sorted({info.get(l, "unknown") for l in labels})
        return " / ".join(dates)
    return "unknown"


@ht.timer
def make_streamlit_app(pdict, df_residents):
    """Streamlit app, optimized for the use case: finding a burger shop location in Berlin."""

    st.set_page_config(
        page_title="OpenStreetMap Berlin",
        layout="wide"
    )

    st.title("Where to open a burger shop in Berlin?")
    st.write("Find districts and postal codes where **many people live but few burger places compete**.")

    # 1. DATA SOURCE
    shown = pdict["sources_shown"]
    src = st.sidebar.selectbox("What to show", list(shown.keys()), format_func=lambda k: shown[k])

    cfg = pdict["sources"][src]

    missing = [f for f in source_files(src, pdict) if not os.path.exists("datasets/" + f)]
    if missing:
        st.error("Dataset not found: " + ", ".join(missing) + ". Run: python download_osm.py")
        return

    pts, plz, dis, quality = prepare_source(src, pdict)

    # 2. CATEGORY FILTER
    subcat = cfg["subcat"]

    options = ["All"] + category_options(
        pts, subcat, pdict["top_n_category"]
    )

    cat = st.sidebar.selectbox(
        pdict["subcat_labels"].get(subcat, subcat),
        options,
        key="cat_" + src
    )

    pts_f = filter_category(pts, subcat, cat)

    # 3. AREA UNIT (districts first)
    key = st.sidebar.radio("Compare by", list(pdict["area_labels"].keys()),
                           format_func=lambda k: pdict["area_labels"][k])
    area_label = pdict["area_labels"][key]
    focus = "All of Berlin"

    if key == "PLZ":
        lookup = plz_district(plz, dis)
        focus = st.sidebar.selectbox("Focus on district", ["All of Berlin"] + sorted(dis["Bezirk"]),
                                     help="Shortlist a district first, then compare its postal codes.")
        areas = plz
        if focus != "All of Berlin":
            areas = plz[plz["PLZ"].map(lookup) == focus]
            pts_f = pts_f[pts_f["PLZ"].isin(areas["PLZ"])]
            area_label = area_label + " in " + focus
    else:
        areas = dis

    # 4. MEASURE and 5. MAP STYLE (plain labels, colour menu removed)
    ind = st.sidebar.selectbox("Measure", list(pdict["indicator_labels"].keys()),
                               format_func=lambda k: pdict["indicator_labels"][k])
    mtype = st.sidebar.selectbox("Map style", pdict["maptypes"],
                                 format_func=lambda k: pdict["maptype_labels"][k])
    colors = pdict["opportunity_colors"]      # green = little competition, red = a lot

    # Stop if no objects match the filter
    if pts_f.empty:
        st.warning("No places found for this selection.")
        return

    # ------------------------------------------------------------ aggregation
    residents = residents_by_area(df_residents, plz, dis, key)
    agg = aggregate(pts_f, areas, key, ind, residents)
    agg["count"] = agg["count"].astype(int)
    agg["residents_per_place"] = np.where(agg["count"] > 0, agg["Einwohner"] / agg["count"].replace(0, np.nan), np.nan)

    # Berlin (or district) reference value of the selected measure
    tot_count, tot_res = agg["count"].sum(), agg["Einwohner"].sum()
    if ind == "Number per 10,000 residents":
        ref = tot_count / tot_res * 10000 if tot_res else np.nan
    elif ind == "Number per km2":
        ref = tot_count / agg["area_km2"].sum()
    else:
        ref = agg["count"].mean()
    ref_name = "Berlin average" if focus == "All of Berlin" else focus + " average"

    ranked = agg.dropna(subset=["value"]).sort_values(["value", "Einwohner"], ascending=[True, False])
    place_word = shown[src].split(" (")[0]

    # ------------------------------------------------------------ key figures
    st.info("**Read with care:** OpenStreetMap is mapped by volunteers. A low number can mean little "
            "competition **or** that places are missing from the map; outer districts are usually mapped less "
            "densely. Check the shortlist on site.", icon="ℹ️")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(place_word + " shown", f"{len(pts_f):,}")
    c2.metric(ref_name, f"{ref:,.2f}", help=pdict["indicator_labels"][ind])
    if not ranked.empty:
        best, worst = ranked.iloc[0], ranked.iloc[-1]
        c3.metric("Least competition", str(best[key]), help=str(best[key]))
        c3.caption(f"{best['value']:,.2f} — {pdict['indicator_labels'][ind].split(' (')[0].lower()}")
        c4.metric("Most competition", str(worst[key]), help=str(worst[key]))
        c4.caption(f"{worst['value']:,.2f} — {pdict['indicator_labels'][ind].split(' (')[0].lower()}")

    # ------------------------------------------------------------ map + shortlist
    left, right = st.columns([11, 9])
    with left:
        st.subheader("Map")
        m = make_map(pts_f, agg, mtype, key=key, colors=colors,
                     caption=pdict["indicator_labels"][ind].split(" (")[0], count_label=place_word)
        st_folium(m, use_container_width=True, height=560, returned_objects=[])
        if mtype == "Choropleth":
            st.caption("Green = few places for the measure chosen (less competition), red = many. "
                       "Grey = fewer than " + str(pdict["min_residents"]) + " residents, no value.")
        st.caption("© OpenStreetMap contributors | Data download: " + _download_date(pdict, src))

    with right:
        st.subheader("Shortlist: least competition")
        short = ranked.head(pdict["shortlist_n"])[[key, "count", "Einwohner", "value", "residents_per_place"]]
        unit = pdict["area_labels"][key]
        short.columns = [unit[:-1] if unit.endswith("s") else unit, "Places",
                         "Residents", "Value", "Residents / place"]
        st.dataframe(short.round(2), hide_index=True, width="stretch",
                     column_config={c: st.column_config.Column(width="small") for c in short.columns[1:]})
        st.caption(f"Value = {pdict['indicator_labels'][ind].split(' (')[0].lower()}. "
                   f"{ref_name}: {ref:,.2f}. Areas with 0 places have no 'Residents / place'.")

    # ------------------------------------------------------------ details
    with st.expander("Full data table"):
        table = agg.drop(columns="geometry").sort_values("value", na_position="last")
        st.dataframe(table.round(2), hide_index=True, width="stretch")
        st.download_button("Download table as CSV", table.to_csv(index=False).encode("utf-8"),
                           file_name="burger_berlin_" + key + ".csv", mime="text/csv")

    with st.expander("Data quality report"):
        st.dataframe(quality, hide_index=True)
        st.caption("Burger places are objects tagged cuisine=burger. Places without a cuisine tag "
                   "(about 20 % of fast food and restaurants) cannot be counted.")

    # ------------------------------------------------------------ chatbot
    ctx = chat.build_context(
        shown[src], cat, area_label,
        pdict["indicator_labels"][ind], pdict["maptype_labels"][mtype], key, pts_f, agg, quality,
        extra=f"{ref_name} of the measure: {ref:.2f}"
    )
    chat.render_chat(ctx, pdict)
