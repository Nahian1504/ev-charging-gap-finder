import sqlite3
from pathlib import Path

import pandas as pd

from . import config


def build_database(
    path: Path, evs: pd.DataFrame, stations: pd.DataFrame, zips: pd.DataFrame, params: dict
) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((config.SQL_DIR / "01_schema.sql").read_text(encoding="utf-8"))
    zips.to_sql("zip_codes", con, if_exists="append", index=False)
    evs.to_sql("ev_registrations", con, if_exists="append", index=False)
    stations.to_sql("charging_stations", con, if_exists="append", index=False)
    con.executemany("INSERT INTO params VALUES (?, ?)", params.items())
    con.executescript((config.SQL_DIR / "02_views.sql").read_text(encoding="utf-8"))
    con.commit()
    return con


def read_views(con: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    queries = {
        "zips": "SELECT * FROM zip_metrics ORDER BY zip",
        "priority": "SELECT * FROM priority_zips ORDER BY priority_rank",
        "counties": "SELECT * FROM county_metrics ORDER BY port_gap DESC",
        "utilities": "SELECT * FROM utility_load ORDER BY added_peak_mw DESC",
        "stations": """
            SELECT s.*, z.county, s.l2_ports + s.dcfc_ports AS total_ports
            FROM charging_stations s
            JOIN zip_codes z ON z.zip = s.zip
            ORDER BY s.station_id
        """,
    }
    return {name: pd.read_sql_query(query, con) for name, query in queries.items()}
