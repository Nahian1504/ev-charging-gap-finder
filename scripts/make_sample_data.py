import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ev_gap import config

PSE, SCL = "PUGET SOUND ENERGY INC||CITY OF TACOMA - (WA)", "CITY OF SEATTLE - (WA)|CITY OF TACOMA"
SNO, AVA = "PUGET SOUND ENERGY INC", "AVISTA CORP"
CLK = "BONNEVILLE POWER ADMINISTRATION||PUD NO 1 OF CLARK COUNTY - (WA)"

# zip, county, city, approximate lat, lon, utility, EVs, stations
ZIPS = [
    ("98052", "King", "Redmond", 47.68, -122.12, PSE, 300, 6),
    ("98033", "King", "Kirkland", 47.68, -122.19, PSE, 200, 1),
    ("98004", "King", "Bellevue", 47.62, -122.21, PSE, 180, 12),
    ("98006", "King", "Bellevue", 47.56, -122.15, PSE, 190, 1),
    ("98074", "King", "Sammamish", 47.62, -122.04, PSE, 170, 0),
    ("98103", "King", "Seattle", 47.67, -122.34, SCL, 140, 3),
    ("98115", "King", "Seattle", 47.69, -122.28, SCL, 170, 2),
    ("98109", "King", "Seattle", 47.63, -122.35, SCL, 60, 10),
    ("98012", "Snohomish", "Bothell", 47.84, -122.20, SNO, 240, 1),
    ("98208", "Snohomish", "Everett", 47.89, -122.19, SNO, 90, 2),
    ("98501", "Thurston", "Olympia", 46.98, -122.87, SNO, 120, 3),
    ("98607", "Clark", "Camas", 45.62, -122.40, CLK, 110, 0),
    ("98661", "Clark", "Vancouver", 45.64, -122.62, CLK, 45, 4),
    ("98402", "Pierce", "Tacoma", 47.25, -122.44, "CITY OF TACOMA - (WA)", 30, 6),
    ("98391", "Pierce", "Bonney Lake", 47.18, -122.17, PSE, 80, 1),
    ("99201", "Spokane", "Spokane", 47.66, -117.43, AVA, 20, 5),
    ("99223", "Spokane", "Spokane", 47.61, -117.36, AVA, 70, 0),
    ("98841", "Okanogan", "Omak", 48.41, -119.53, "PUD NO 1 OF OKANOGAN COUNTY", 5, 1),
]
MODELS = [("TESLA", "MODEL Y", 1), ("TESLA", "MODEL 3", 1), ("NISSAN", "LEAF", 1)]
MODELS += [("CHEVROLET", "BOLT EV", 1), ("TOYOTA", "PRIUS PRIME", 0), ("JEEP", "WRANGLER", 0)]


def main() -> None:
    rng = random.Random(42)
    evs, stations, vehicle = [], [], 900_000_000
    for zip_code, county, city, lat, lon, utility, ev_count, station_count in ZIPS:
        for i in range(ev_count):
            make, model, bev = rng.choices(MODELS, weights=[30, 20, 10, 8, 8, 6])[0]
            kind = "Battery Electric Vehicle (BEV)" if bev else "Plug-in Hybrid Electric Vehicle (PHEV)"
            messy_zip = {0: f"{zip_code}-1234", 1: f"{zip_code}.0"}.get(i % 25, zip_code)
            vehicle += 1
            evs.append(
                [county, city, "WA", messy_zip, rng.randint(2015, 2026), make, model, kind]
                + [vehicle, utility]
            )
        for i in range(station_count):
            stations.append(
                ["ELEC", f"Sample Station {zip_code}-{i + 1}", city, "WA", zip_code]
                + ["public", "E", "", rng.choice([2, 2, 4, 6]), rng.choice([None, None, 4, 8])]
                + [rng.choice(["ChargePoint Network", "Tesla", "Non-Networked"])]
                + [round(lat + rng.uniform(-0.01, 0.01), 5), round(lon + rng.uniform(-0.01, 0.01), 5)]
                + [len(stations) + 1]
            )

    evs += [evs[0], evs[1]]  # duplicates
    evs.append(["San Diego", "San Diego", "CA", "92101", 2022, "TESLA", "MODEL Y", "Battery", 1, ""])
    evs.append([None, None, "WA", None, 2022, "TESLA", "MODEL Y", "Battery", 2, ""])
    template = ["ELEC", "Sample Bad Row", "Redmond", "WA", "98052"]
    stations.append(template + ["private", "E", "", 50, 50, "Tesla", 47.68, -122.12, 9001])
    stations.append(template + ["public", "P", "", 50, 50, "Tesla", 47.68, -122.12, 9002])
    stations.append(template + ["public", "E", "", 2, None, "Tesla", 0.0, 0.0, 9003])
    stations.append(["LPG"] + template[1:] + ["public", "E", "", 50, 50, "Tesla", 47.68, -122.12, 9004])

    config.SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    ev_columns = config.EV_FIELDS.split(",")
    pd.DataFrame(evs, columns=ev_columns).to_csv(config.SAMPLE_DIR / config.EV_FILE, index=False)
    station_columns = ["Fuel Type Code", "Station Name", "City", "State", "ZIP", "Access Code"]
    station_columns += ["Status Code", "EV Level1 EVSE Num", "EV Level2 EVSE Num"]
    station_columns += ["EV DC Fast Count", "EV Network", "Latitude", "Longitude", "ID"]
    pd.DataFrame(stations, columns=station_columns).to_csv(
        config.SAMPLE_DIR / config.STATION_FILE, index=False
    )
    centers = pd.DataFrame([(z[0], z[3], z[4]) for z in ZIPS], columns=["GEOID", "INTPTLAT", "INTPTLONG"])
    centers.to_csv(config.SAMPLE_DIR / config.ZIP_FILE, sep="\t", index=False)
    print(f"Wrote {len(evs):,} vehicles and {len(stations)} stations to {config.SAMPLE_DIR}")


if __name__ == "__main__":
    main()
