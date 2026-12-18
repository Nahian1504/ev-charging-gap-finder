-- Tables
DROP VIEW IF EXISTS utility_load;
DROP VIEW IF EXISTS county_metrics;
DROP VIEW IF EXISTS priority_zips;
DROP VIEW IF EXISTS zip_metrics;
DROP VIEW IF EXISTS zip_counts;
DROP TABLE IF EXISTS ev_registrations;
DROP TABLE IF EXISTS charging_stations;
DROP TABLE IF EXISTS zip_codes;
DROP TABLE IF EXISTS params;

CREATE TABLE zip_codes (
    zip          TEXT PRIMARY KEY,
    latitude     DOUBLE PRECISION,
    longitude    DOUBLE PRECISION,
    county       TEXT NOT NULL,
    utility      TEXT NOT NULL,
    nearby_evs   INTEGER NOT NULL,   -- EVs in ZIPs centered within 5 miles
    nearby_ports INTEGER NOT NULL    -- public ports within 5 miles
);

CREATE TABLE ev_registrations (
    vehicle_id TEXT PRIMARY KEY,
    zip        TEXT NOT NULL REFERENCES zip_codes (zip),
    county     TEXT,
    model_year INTEGER,
    make       TEXT,
    model      TEXT,
    powertrain TEXT NOT NULL CHECK (powertrain IN ('BEV', 'PHEV')),
    utility    TEXT
);

CREATE TABLE charging_stations (
    station_id   TEXT PRIMARY KEY,
    station_name TEXT,
    network      TEXT,
    city         TEXT,
    zip          TEXT NOT NULL REFERENCES zip_codes (zip),
    latitude     DOUBLE PRECISION,
    longitude    DOUBLE PRECISION,
    l2_ports     INTEGER NOT NULL,
    dcfc_ports   INTEGER NOT NULL
);

CREATE TABLE params (
    name  TEXT PRIMARY KEY,
    value DOUBLE PRECISION NOT NULL
);

CREATE INDEX idx_ev_zip ON ev_registrations (zip);
CREATE INDEX idx_station_zip ON charging_stations (zip);
