from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
RAW_DIR = ROOT / "data" / "raw"
SAMPLE_DIR = ROOT / "data" / "sample"
OUTPUT_DIR = ROOT / "outputs"
ASSETS_DIR = ROOT / "assets"

STATE = "WA"
STATE_ZIPS = ("98001", "99499") 
# Washington bounding box: lat_min, lat_max, lon_min, lon_max
STATE_BOUNDS = (45.5, 49.1, -124.9, -116.8)

EV_FILE = "ev_registrations.csv"
STATION_FILE = "charging_stations.csv"
ZIP_FILE = "zip_centroids.txt"

EV_URL = "https://data.wa.gov/resource/f6w7-q2d2.csv"
EV_FIELDS = "county,city,state,zip_code,model_year,make,model,ev_type,dol_vehicle_id,electric_utility"
STATION_URL = "https://developer.nlr.gov/api/alt-fuel-stations/v1.csv"
ZIP_URL = (
    "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_zcta_national.zip"
)

NEARBY_MILES = 5.0
TOP_N = 10

SQL_PARAMS = {
    "min_evs": 500,  # ignore ZIPs with fewer EVs: their ratios are noise
    "dcfc_kw": 150,  # nameplate kW per DC fast port
    "l2_kw": 7.2,  # nameplate kW per Level 2 port
    "coincidence": 0.4,  # share of new ports charging at the same peak moment
}
SAMPLE_MIN_EVS = 40

# key: (label, unit, low, base, high, source)
PLANNING = "Planning assumption. Replace with local data before investing."
ASSUMPTIONS = {
    "miles_per_day": ("Miles driven per battery EV per day", "miles", 25, 31, 37, PLANNING),
    "kwh_per_mile": ("Energy used per mile", "kWh", 0.28, 0.30, 0.33, PLANNING),
    "public_share": ("Share of energy from public chargers", "%", 0.10, 0.20, 0.30, PLANNING),
    "dcfc_share": ("Share of public energy from DC fast", "%", 0.60, 0.70, 0.80, PLANNING),
    "dcfc_price": (
        "DC fast price to driver",
        "$/kWh",
        0.45,
        0.54,
        0.60,
        "Base: US average, Paren Q3 2026 fast charging report. Low and high are assumptions.",
    ),
    "l2_price": ("Level 2 price to driver", "$/kWh", 0.20, 0.30, 0.35, PLANNING),
    "energy_cost": (
        "Electricity cost",
        "$/kWh",
        0.16,
        0.1183,
        0.10,
        "Base: EIA Electric Power Monthly table 5.6.B, Washington commercial, "
        "Jan-Sep 2026. Low and high are assumptions. Demand charges may add to this.",
    ),
    "dcfc_avg_kw": ("Average power delivered per DC fast port in use", "kW", 50, 60, 75, PLANNING),
    "l2_avg_kw": ("Average power delivered per Level 2 port in use", "kW", 6, 6.6, 7.2, PLANNING),
    "target_util": (
        "Target utilization (share of the day in use)",
        "%",
        0.12,
        0.159,
        0.20,
        "Base: US average, Paren Q3 2026 fast charging report. Low and high are assumptions.",
    ),
    "new_ports": ("New DC fast ports per site", "ports", 4, 4, 4, "Typical highway site size."),
    "capex_per_port": ("Installed cost per DC fast port", "$", 180000, 150000, 120000, PLANNING),
    "opex_per_port": ("Yearly operating cost per port", "$", 8000, 6000, 4000, PLANNING),
}
