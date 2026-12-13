import pandas as pd

from osm_berlin.geo_analysis.domain.filters import category_options, filter_category


def make_places():
    return pd.DataFrame({
        "name":    ["Burger Bros", "Pizza Uno", "Grill Haus", "No Tag"],
        "cuisine": ["burger;american", "pizza", "burger", None],
    })


def test_filter_category_finds_matching_rows():
    result = filter_category(make_places(), "cuisine", "burger")
    assert list(result["name"]) == ["Burger Bros", "Grill Haus"]


def test_filter_category_all_keeps_every_row():
    result = filter_category(make_places(), "cuisine", "All")
    assert len(result) == 4


def test_filter_category_missing_column_returns_empty_table():
    result = filter_category(make_places(), "brand", "burger")
    assert result.empty


def test_category_options_most_frequent_first():
    assert category_options(make_places(), "cuisine", n=2) == ["burger", "american"]




def test_filter_category_ignores_spaces_after_semicolon():
    places = pd.DataFrame({"name": ["Corner Grill", "Kebab Haus"], "cuisine": ["pizza; burger", "kebab"]})
    result = filter_category(places, "cuisine", "burger")
    assert list(result["name"]) == ["Corner Grill"]


def test_category_options_missing_column_returns_empty_list():
    assert category_options(make_places(), "brand") == []
