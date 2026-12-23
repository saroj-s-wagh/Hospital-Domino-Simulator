-- Star schema: hospitals, neighborhoods and counties around one drive-time fact.
CREATE OR REPLACE TABLE dw.dim_county AS
SELECT county_fips, county_name, state, rucc_2023,
       COALESCE(rucc_2023, 1) >= 4 AS is_rural      -- USDA codes 4-9
FROM stg.county;

CREATE OR REPLACE TABLE dw.dim_hospital AS
SELECT ROW_NUMBER() OVER (ORDER BY h.hospital_id) - 1 AS hospital_key,
       h.hospital_id, h.hospital_name, h.city, h.state, h.county_fips, c.county_name,
       COALESCE(c.is_rural, FALSE) AS is_rural, h.lat, h.lon, h.location_source,
       h.er_visits, h.visits_estimated,
       h.visits_basis,          -- medicare, published (one site), split (share of a license total) or estimated
       h.license_id,            -- several ERs can share one Medicare license
       h.site_kind, h.change    -- hospital or er_only; unchanged, moved or added in the correction
FROM stg.hospital h LEFT JOIN dw.dim_county c USING (county_fips);

CREATE OR REPLACE TABLE dw.dim_block_group AS
SELECT ROW_NUMBER() OVER (ORDER BY bg_id) - 1 AS bg_key, bg_id, county_fips, population, lat, lon
FROM stg.block_group;

-- One row per neighborhood and ER, nearest first
CREATE OR REPLACE TABLE dw.fact_drive_time AS
SELECT b.bg_key, h.hospital_key, d.minutes,
       ROW_NUMBER() OVER (PARTITION BY b.bg_key ORDER BY d.minutes, h.hospital_key) AS nearness
FROM stg.drive_time d
JOIN dw.dim_block_group b USING (bg_id)
JOIN dw.dim_hospital    h USING (hospital_id);
