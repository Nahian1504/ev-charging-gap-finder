import pandas as pd
import pytest

from ev_gap import config
from ev_gap.clean import (
    clean_evs,
    clean_stations,
    miles_between,
    normalize_columns,
    primary_utility,
    standardize_zip,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("98052", "98052"),
        (" 98052 ", "98052"),
        ("98052-1234", "98052"),
        ("980521234", "98052"),
        ("98052.0", "98052"),
        (98052, "98052"),
        (98052.0, "98052"),
        ("2139", "02139"),
        ("123", None),
        ("ABCDE", None),
        ("00000", None),
        ("", None),
        (None, None),
        (float("nan"), None),
    ],
)
def test_standardize_zip(raw, expected):
    assert standardize_zip(raw) == expected


def test_api_and_website_headers_match():
    api = normalize_columns(pd.DataFrame(columns=["zip", "ev_dc_fast_num", "id"]))
    website = normalize_columns(pd.DataFrame(columns=["ZIP", "EV DC Fast Count", "ID"]))
    assert list(api.columns) == list(website.columns) == ["zip", "dcfc_ports", "station_id"]


def test_ev_cleaning_removes_bad_rows():
    evs, log = clean_evs(config.SAMPLE_DIR / config.EV_FILE)
    assert evs["vehicle_id"].is_unique
    assert evs["zip"].str.fullmatch(r"\d{5}").all()
    assert "92101" not in set(evs["zip"])  # registered out of state
    assert log["ev_rows_clean"] == 2220
    assert set(evs["powertrain"]) == {"BEV", "PHEV"}
    assert not evs["utility"].str.contains("|", regex=False).any()


def test_station_cleaning_keeps_only_open_public_electric():
    stations, log = clean_stations(config.SAMPLE_DIR / config.STATION_FILE)
    ids = set(stations["station_id"])
    assert not ids & {"9001", "9002", "9004"}  # private, planned, propane
    bad = stations[stations["station_id"] == "9003"].iloc[0] 
    assert pd.isna(bad["latitude"]) and bad["l2_ports"] == 2
    assert log["station_bad_coordinates"] == 1


def test_missing_column_gives_clear_error(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError, match="missing columns"):
        clean_evs(path)


def test_distance_seattle_to_spokane():
    assert miles_between(47.6062, -122.3321, 47.6588, -117.4260) == pytest.approx(229, abs=3)


def test_primary_utility_skips_the_wholesaler():
    assert primary_utility("BONNEVILLE POWER ADMINISTRATION||PUD NO 1") == "PUD NO 1"
    assert primary_utility("BONNEVILLE POWER ADMINISTRATION") == "BONNEVILLE POWER ADMINISTRATION"
    assert primary_utility(None) == "Unknown"
