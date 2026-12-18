import pandas as pd
import pytest
from openpyxl import load_workbook

from ev_gap import config
from ev_gap.database import build_database, read_views
from ev_gap.download import download_all
from ev_gap.export import replace_block
from ev_gap.revenue import add_revenue, scenario
from run_pipeline import run


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    folder = tmp_path_factory.mktemp("out")
    return folder, run(sample=True, output_dir=folder)


@pytest.fixture
def tiny(tmp_path):
    zips = pd.DataFrame(
        [("98001", 47.3, -122.2, "King", "PSE", 9, 1), ("98002", 47.3, -122.0, "King", "PSE", 3, 3)],
        columns=["zip", "latitude", "longitude", "county", "utility", "nearby_evs", "nearby_ports"],
    )
    evs = pd.DataFrame({"vehicle_id": [str(i) for i in range(12)]})
    evs["zip"] = ["98001"] * 9 + ["98002"] * 3
    evs = evs.assign(county="King", model_year=2024, make="X", model="Y", utility="PSE")
    evs["powertrain"] = ["BEV"] * 10 + ["PHEV"] * 2
    stations = pd.DataFrame(
        [("a", "98001", 1, 0), ("b", "98002", 1, 1), ("c", "98002", 1, 0)],
        columns=["station_id", "zip", "l2_ports", "dcfc_ports"],
    )
    stations = stations.assign(station_name="S", network="N", city="C", latitude=47.3, longitude=-122)
    params = {**config.SQL_PARAMS, "min_evs": 1}
    con = build_database(tmp_path / "tiny.db", evs, stations, zips, params)
    yield read_views(con)
    con.close()


def test_ratio_and_gap_by_hand(tiny):
    rows = tiny["zips"].set_index("zip")
    assert rows.loc["98001", "evs_per_port"] == 9
    assert rows.loc["98001", "state_evs_per_port"] == 3
    assert rows.loc["98001", "port_gap"] == 2  
    assert rows.loc["98001", "access_level"] == "Severe gap"
    assert rows.loc["98002", "ev_count"] == 3  
    assert list(tiny["priority"]["zip"]) == ["98001"]


def test_totals_survive_the_joins(result):
    _, views = result
    assert views["zips"]["ev_count"].sum() == 2220
    assert views["zips"]["total_ports"].sum() == views["stations"]["total_ports"].sum()
    assert views["counties"]["ev_count"].sum() == 2220
    assert views["zips"]["port_gap"].sum() == pytest.approx(0, abs=1e-6)


def test_priority_rules(result):
    _, views = result
    priority = views["priority"]
    assert (priority["gap_holds_nearby"] == 1).all()
    assert (priority["ev_count"] >= config.SAMPLE_MIN_EVS).all()
    assert priority["port_gap"].is_monotonic_decreasing


def test_revenue_by_hand():
    row = pd.DataFrame([{"bev_count": 1000, "l2_ports": 0, "dcfc_ports": 0}])
    out = add_revenue(row, scenario("Base")).iloc[0]
    assert out["public_kwh_day"] == pytest.approx(1860)  # 1000 x 31 x 0.30 x 20%
    assert out["potential_revenue_day"] == pytest.approx(1302 * 0.54 + 558 * 0.30)
    assert out["new_site_kwh_day"] == pytest.approx(4 * 24 * 60 * 0.159)
    assert pd.isna(out["dcfc_utilization"])


def test_outputs_exist_and_excel_has_formulas(result):
    folder, views = result
    for name in ("zip_metrics", "stations", "county_metrics", "utility_load"):
        assert len(pd.read_csv(folder / "tableau" / f"tableau_{name}.csv")) > 0
    sheet = load_workbook(folder / "charging_revenue_model.xlsx")["Top 10 Model"]
    assert str(sheet["J6"].value).startswith("=")
    assert sheet["B6"].value == views["priority"]["zip"].iloc[0]


def test_replace_block():
    text = "a <!-- x:start -->old<!-- x:end --> b"
    assert replace_block(text, "x", "new") == "a <!-- x:start -->\nnew\n<!-- x:end --> b"


def test_download_hides_the_api_key(monkeypatch, tmp_path):
    class Response:
        status_code = 403

    monkeypatch.setenv("AFDC_API_KEY", "secret-key")
    monkeypatch.setattr("ev_gap.download.requests.get", lambda *a, **k: Response())
    for name in (config.EV_FILE, config.ZIP_FILE):
        (tmp_path / name).touch()
    with pytest.raises(RuntimeError) as error:
        download_all(tmp_path)
    assert "403" in str(error.value) and "secret-key" not in str(error.value)
