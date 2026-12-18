-- 1. Which ZIPs should get the next stations?
SELECT priority_rank, zip, county, ev_count, total_ports, evs_per_port, port_gap
FROM priority_zips
ORDER BY priority_rank
LIMIT 10;

-- 2. Which ZIPs look like deserts until you count chargers just over the ZIP line?
SELECT zip, county, ev_count, total_ports, nearby_ports, nearby_evs_per_port
FROM zip_metrics
WHERE access_level IN ('No public chargers', 'Severe gap', 'Underserved')
  AND gap_holds_nearby = 0
ORDER BY ev_count DESC;

-- 3. How does each county compare with the state average?
SELECT county, ev_count, total_ports, evs_per_port, port_gap
FROM county_metrics
WHERE ev_count >= (SELECT value FROM params WHERE name = 'min_evs')
ORDER BY port_gap DESC;

-- 4. Which utilities face the most added load?
SELECT utility, priority_zip_count, ports_missing, added_peak_mw
FROM utility_load
ORDER BY added_peak_mw DESC;

-- 5. Where do fast chargers depend most on one network?
WITH by_network AS (
    SELECT z.county, s.network, SUM(s.dcfc_ports) AS ports
    FROM charging_stations s
    JOIN zip_codes z ON z.zip = s.zip
    GROUP BY z.county, s.network
),
ranked AS (
    SELECT
        county,
        network,
        ports,
        1.0 * ports / NULLIF(SUM(ports) OVER (PARTITION BY county), 0) AS share,
        ROW_NUMBER() OVER (PARTITION BY county ORDER BY ports DESC, network) AS position
    FROM by_network
)
SELECT county, network, ports, share
FROM ranked
WHERE position = 1 AND ports > 0
ORDER BY share DESC, ports DESC;
