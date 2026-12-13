"""Filtering places by a category (bounded context: Geo analysis, domain layer).

Pure functions: they take a table and return a result.
No Streamlit, no download, no file access.
They work on any pandas DataFrame or GeoDataFrame.
"""


def split_values(series):
    """'italian;pizza' -> ['italian', 'pizza'] (empty list if missing)."""
    return series.fillna("").astype(str).str.split(";").apply(lambda v: [x.strip() for x in v if x.strip()])


def category_options(gdf, col, n=10):
    """Return the n most frequent values of a multi-valued attribute."""

    if col not in gdf.columns:
        return []

    values = split_values(gdf[col]).explode()

    return (
        values.dropna()
        .value_counts()
        .head(n)
        .index
        .tolist()
    )


def filter_category(gdf, col, category):
    """Filter objects by the selected category ("All" keeps everything)."""

    if category == "All":
        return gdf

    if col not in gdf.columns:
        return gdf.iloc[0:0].copy()

    mask = split_values(gdf[col]).apply(
        lambda values: category in values
    )

    return gdf[mask].copy()
