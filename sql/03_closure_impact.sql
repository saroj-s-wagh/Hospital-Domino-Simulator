-- What happens to each neighborhood if its nearest ER closes, then add up per ER.
-- No other ER within 90 minutes: counted as 90, so the added time is a minimum.
CREATE OR REPLACE TABLE dw.fact_closure_neighborhood AS
WITH ranked AS (
  SELECT bg_key, hospital_key, minutes, nearness,
         LEAD(minutes) OVER (PARTITION BY bg_key ORDER BY nearness) AS next_minutes
  FROM dw.fact_drive_time
)
SELECT r.hospital_key, r.bg_key, b.population,
       r.minutes AS minutes_now,
       COALESCE(r.next_minutes, 90) AS minutes_after,
       r.next_minutes IS NULL AS no_other_er_90,
       r.minutes <= 30 AND COALESCE(r.next_minutes, 90) > 30 AS loses_30,
       r.minutes <= 60 AND COALESCE(r.next_minutes, 90) > 60 AS loses_60
FROM ranked r JOIN dw.dim_block_group b USING (bg_key)
WHERE r.nearness = 1;

CREATE OR REPLACE TABLE dw.fact_closure_impact AS
SELECT h.hospital_key,
       COALESCE(SUM(f.population), 0)                              AS people_nearest,
       COALESCE(SUM(f.population) FILTER (WHERE f.loses_30), 0)    AS people_past_30,
       COALESCE(SUM(f.population) FILTER (WHERE f.loses_60), 0)    AS people_past_60,
       COALESCE(SUM(f.population * (f.minutes_after - f.minutes_now)) / NULLIF(SUM(f.population), 0), 0) AS avg_added_minutes
FROM dw.dim_hospital h LEFT JOIN dw.fact_closure_neighborhood f USING (hospital_key)
GROUP BY h.hospital_key;
