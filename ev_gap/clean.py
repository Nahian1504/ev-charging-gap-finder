import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

# The API, the website export and data.wa.gov name the same column differently.
ALIASES = {
    "zip_code": "zip",
    "postal_code": "zip",
    "electric_vehicle_type": "ev_type",
    "dol_vehicle_id": "vehicle_id",
    "id": "station_id",
    "ev_level1_evse_num": "l1_ports",
    "ev_level2_evse_num": "l2_ports",
    "ev_dc_fast_num": "dcfc_ports",
    "ev_dc_fast_count": "dcfc_ports",
    "ev_network": "network",
}


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    names = [re.sub(r"[^a-z0-9]+", "_", str(c).lower()).strip("_") for c in df.columns]
    df = df.copy()
    df.columns = [ALIASES.get(n, n) for n in names]
    return df


def require(df: pd.DataFrame, columns: list[str], label: str) -> None:
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"{label} is missing columns {missing}. Found: {list(df.columns)}")


def standardize_zip(value) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = re.sub(r"\.0+$", "", str(value).strip())
    match = re.fullmatch(r"(\d{5})(?:-?\d{4})?|(\d{4})", text)
    if not match:
        return None
    code = match.group(1) or match.group(2).zfill(5)
    return None if code == "00000" else code


def primary_utility(value) -> str:
    names = [n.strip() for n in str(value).split("|") if n.strip()] if pd.notna(value) else []
    local = [n for n in names if not n.startswith("BONNEVILLE")]
    return (local or names or ["Unknown"])[0]


def keep_state_zips(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(zip=df["zip"].map(standardize_zip)).dropna(subset=["zip"])
    return df[df["zip"].between(*config.STATE_ZIPS)]


def clean_evs(path: Path) -> tuple[pd.DataFrame, dict]:
    df = normalize_columns(pd.read_csv(path, dtype=str))
    require(df, ["zip", "state", "county", "ev_type", "vehicle_id", "electric_utility"], "EV file")
    log = {"ev_rows_raw": len(df)}

    df = df[df["state"].str.strip().str.upper() == config.STATE]
    log["ev_rows_in_state"] = len(df)
    df = keep_state_zips(df).dropna(subset=["vehicle_id"])
    df = df.drop_duplicates("vehicle_id")

    is_bev = df["ev_type"].str.contains("Battery", case=False, na=False)
    utility = df["electric_utility"].map(primary_utility)
    out = pd.DataFrame(
        {
            "vehicle_id": df["vehicle_id"],
            "zip": df["zip"],
            "county": df["county"].str.strip().str.title(),
            "model_year": pd.to_numeric(df["model_year"], errors="coerce").astype("Int64"),
            "make": df["make"].str.strip().str.title(),
            "model": df["model"].str.strip(),
            "powertrain": np.where(is_bev, "BEV", "PHEV"),
            "utility": utility,
        }
    )
    log["ev_rows_clean"] = len(out)
    return out.reset_index(drop=True), log


def clean_stations(path: Path) -> tuple[pd.DataFrame, dict]:
    df = normalize_columns(pd.read_csv(path, dtype=str, low_memory=False))
    needed = ["station_id", "station_name", "zip", "state", "latitude", "longitude"]
    needed += ["access_code", "status_code", "l2_ports", "dcfc_ports"]
    require(df, needed, "Station file")
    log = {"station_rows_raw": len(df)}

    if "fuel_type_code" in df:
        df = df[df["fuel_type_code"].str.upper() == "ELEC"]
    keep = (
        (df["state"].str.upper() == config.STATE)
        & (df["access_code"].str.lower() == "public")
        & (df["status_code"].str.upper() == "E")  
    )
    df = df[keep].drop_duplicates("station_id")
    log["station_rows_public_open"] = len(df)
    df = keep_state_zips(df)
    log["station_rows_wrong_zip"] = log["station_rows_public_open"] - len(df)

    lat = pd.to_numeric(df["latitude"], errors="coerce")
    lon = pd.to_numeric(df["longitude"], errors="coerce")
    lat_min, lat_max, lon_min, lon_max = config.STATE_BOUNDS
    valid = lat.between(lat_min, lat_max) & lon.between(lon_min, lon_max)
    log["station_bad_coordinates"] = int((~valid).sum())

    def ports(name: str) -> pd.Series:
        return pd.to_numeric(df[name], errors="coerce").fillna(0).clip(lower=0).astype(int)

    out = pd.DataFrame(
        {
            "station_id": df["station_id"],
            "station_name": df["station_name"].str.strip(),
            "network": df["network"].fillna("Unknown") if "network" in df else "Unknown",
            "city": df["city"].str.strip() if "city" in df else None,
            "zip": df["zip"],
            "latitude": lat.where(valid),
            "longitude": lon.where(valid),
            "l2_ports": ports("l2_ports"),
            "dcfc_ports": ports("dcfc_ports"),
        }
    )
    log["station_rows_clean"] = len(out)
    return out.reset_index(drop=True), log


def read_centroids(path: Path) -> pd.DataFrame:
    with open(path, encoding="utf-8") as handle:
        separator = "|" if "|" in handle.readline() else "\t"
    df = normalize_columns(pd.read_csv(path, sep=separator, dtype=str))
    require(df, ["geoid", "intptlat", "intptlong"], "ZIP centroid file")
    return pd.DataFrame(
        {
            "zip": df["geoid"].map(standardize_zip),
            "latitude": df["intptlat"].astype(float),
            "longitude": df["intptlong"].astype(float),
        }
    ).drop_duplicates("zip")


def miles_between(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = (np.radians(x) for x in (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2
    a = a + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(a))


def _most_common(df: pd.DataFrame, column: str) -> pd.Series:
    counts = df.groupby(["zip", column]).size().reset_index(name="n")
    counts = counts.sort_values(["zip", "n", column], ascending=[True, False, True])
    return counts.drop_duplicates("zip").set_index("zip")[column]


def build_zip_table(evs: pd.DataFrame, stations: pd.DataFrame, centroids: pd.DataFrame) -> pd.DataFrame:
    zips = pd.DataFrame({"zip": sorted(set(evs["zip"]) | set(stations["zip"]))})
    zips = zips.merge(centroids, on="zip", how="left")

    # PO-box style ZIPs have no Census centroid: fall back to their stations' average.
    fallback = stations.groupby("zip")[["latitude", "longitude"]].mean()
    for column in ("latitude", "longitude"):
        zips[column] = zips[column].fillna(zips["zip"].map(fallback[column]))

    zips["county"] = zips["zip"].map(_most_common(evs, "county")).fillna("Unknown")
    zips["utility"] = zips["zip"].map(_most_common(evs, "utility")).fillna("Unknown")

    ev_count = zips["zip"].map(evs.groupby("zip").size()).fillna(0).to_numpy()
    ports = (stations["l2_ports"] + stations["dcfc_ports"]).to_numpy()
    nearby_evs, nearby_ports = [], []
    for row in zips.itertuples():
        # Comparisons with missing coordinates are False.
        near_zip = miles_between(
            row.latitude, row.longitude, zips["latitude"].to_numpy(), zips["longitude"].to_numpy()
        )
        near_station = miles_between(
            row.latitude,
            row.longitude,
            stations["latitude"].to_numpy(),
            stations["longitude"].to_numpy(),
        )
        in_zip = (zips["zip"] == row.zip).to_numpy()
        in_station = (stations["zip"] == row.zip).to_numpy()
        nearby_evs.append(int(ev_count[(near_zip <= config.NEARBY_MILES) | in_zip].sum()))
        nearby_ports.append(int(ports[(near_station <= config.NEARBY_MILES) | in_station].sum()))
    zips["nearby_evs"] = nearby_evs
    zips["nearby_ports"] = nearby_ports
    return zips
