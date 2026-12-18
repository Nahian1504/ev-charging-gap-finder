CREATE VIEW zip_counts AS
WITH ev AS (
    SELECT
        zip,
        COUNT(*) AS ev_count,
        SUM(CASE WHEN powertrain = 'BEV' THEN 1 ELSE 0 END) AS bev_count
    FROM ev_registrations
    GROUP BY zip
),
chargers AS (
    SELECT
        zip,
        COUNT(*) AS station_count,
        SUM(l2_ports) AS l2_ports,
        SUM(dcfc_ports) AS dcfc_ports
    FROM charging_stations
    GROUP BY zip
)
SELECT
    z.zip,
    z.county,
    z.utility,
    z.latitude,
    z.longitude,
    z.nearby_evs,
    z.nearby_ports,
    COALESCE(ev.ev_count, 0) AS ev_count,
    COALESCE(ev.bev_count, 0) AS bev_count,
    COALESCE(c.station_count, 0) AS station_count,
    COALESCE(c.l2_ports, 0) AS l2_ports,
    COALESCE(c.dcfc_ports, 0) AS dcfc_ports,
    COALESCE(c.l2_ports, 0) + COALESCE(c.dcfc_ports, 0) AS total_ports
FROM zip_codes z
LEFT JOIN ev ON ev.zip = z.zip
LEFT JOIN chargers c ON c.zip = z.zip;

CREATE VIEW zip_metrics AS
WITH benchmark AS (
    SELECT 1.0 * SUM(ev_count) / NULLIF(SUM(total_ports), 0) AS state_evs_per_port
    FROM zip_counts
),
ratios AS (
    SELECT
        c.*,
        b.state_evs_per_port,
        1.0 * c.ev_count / NULLIF(c.total_ports, 0) AS evs_per_port,
        1.0 * c.nearby_evs / NULLIF(c.nearby_ports, 0) AS nearby_evs_per_port,
        c.ev_count / b.state_evs_per_port - c.total_ports AS port_gap
    FROM zip_counts c
    CROSS JOIN benchmark b
)
SELECT
    r.*,
    CASE
        WHEN ev_count < (SELECT value FROM params WHERE name = 'min_evs') THEN 'Too few EVs to judge'
        WHEN total_ports = 0 THEN 'No public chargers'
        WHEN evs_per_port >= 2.0 * state_evs_per_port THEN 'Severe gap'
        WHEN evs_per_port >= 1.25 * state_evs_per_port THEN 'Underserved'
        WHEN evs_per_port >= 0.75 * state_evs_per_port THEN 'Near average'
        ELSE 'Well served'
    END AS access_level,
    CASE
        WHEN nearby_ports = 0 THEN 1
        WHEN nearby_evs_per_port > state_evs_per_port THEN 1
        ELSE 0
    END AS gap_holds_nearby
FROM ratios r;

CREATE VIEW priority_zips AS
SELECT
    ROW_NUMBER() OVER (ORDER BY port_gap DESC, zip) AS priority_rank,
    m.*
FROM zip_metrics m
WHERE access_level IN ('No public chargers', 'Severe gap', 'Underserved')
  AND gap_holds_nearby = 1;

CREATE VIEW county_metrics AS
SELECT
    county,
    SUM(ev_count) AS ev_count,
    SUM(bev_count) AS bev_count,
    SUM(station_count) AS station_count,
    SUM(l2_ports) AS l2_ports,
    SUM(dcfc_ports) AS dcfc_ports,
    SUM(total_ports) AS total_ports,
    1.0 * SUM(ev_count) / NULLIF(SUM(total_ports), 0) AS evs_per_port,
    MAX(state_evs_per_port) AS state_evs_per_port,
    SUM(ev_count) / MAX(state_evs_per_port) - SUM(total_ports) AS port_gap
FROM zip_metrics
GROUP BY county;

CREATE VIEW utility_load AS
WITH mix AS (
    SELECT 1.0 * SUM(dcfc_ports) / NULLIF(SUM(total_ports), 0) AS dcfc_share
    FROM zip_counts
),
kw AS (
    SELECT
        dcfc_share * (SELECT value FROM params WHERE name = 'dcfc_kw')
        + (1 - dcfc_share) * (SELECT value FROM params WHERE name = 'l2_kw') AS kw_per_port
    FROM mix
)
SELECT
    p.utility,
    COUNT(*) AS priority_zip_count,
    SUM(p.ev_count) AS ev_count,
    SUM(p.port_gap) AS ports_missing,
    SUM(p.port_gap) * MAX(kw.kw_per_port)
        * (SELECT value FROM params WHERE name = 'coincidence') / 1000.0 AS added_peak_mw
FROM priority_zips p
CROSS JOIN kw
GROUP BY p.utility;
