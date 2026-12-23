SELECT 'duplicate ER ids' AS check_name, COUNT(*) - COUNT(DISTINCT hospital_id) AS found, 0 AS allowed FROM dw.dim_hospital
UNION ALL SELECT 'ERs without a location or county', COUNT(*) FILTER (WHERE lat IS NULL OR county_fips IS NULL), 0 FROM dw.dim_hospital
UNION ALL SELECT 'NC ERs placed outside NC', COUNT(*) FILTER (WHERE state = 'NC' AND county_fips NOT LIKE '37%'), 0 FROM dw.dim_hospital
UNION ALL SELECT 'NC ERs placed only by town or ZIP', COUNT(*) FILTER (WHERE state = 'NC' AND location_source <> 'address'), 0 FROM dw.dim_hospital
UNION ALL SELECT 'Medicare-listed NC ERs now missing', COUNT(*) FILTER (WHERE hospital_id NOT IN (SELECT hospital_id FROM rpt.scores)), 0 FROM stg.before_correction
UNION ALL SELECT 'two ERs within 0.2 miles', COUNT(*), 0 FROM dw.dim_hospital a JOIN dw.dim_hospital b ON a.hospital_key < b.hospital_key AND a.state = 'NC' AND ABS(a.lat - b.lat) < 0.003 AND ABS(a.lon - b.lon) < 0.0035
UNION ALL SELECT 'drive-time rows lost in joins', (SELECT COUNT(*) FROM stg.drive_time) - COUNT(*), 0 FROM dw.fact_drive_time
UNION ALL SELECT 'drive times outside 0-90 minutes', COUNT(*) FILTER (WHERE minutes < 0 OR minutes > 90.05), 0 FROM dw.fact_drive_time
UNION ALL SELECT 'neighborhoods counted twice', COUNT(*) - COUNT(DISTINCT bg_key), 0 FROM dw.fact_closure_neighborhood
UNION ALL SELECT 'closures that shorten a trip', COUNT(*) FILTER (WHERE minutes_after < minutes_now), 0 FROM dw.fact_closure_neighborhood
UNION ALL SELECT 'NC neighborhoods missing (expected 7,111)', 7111 - COUNT(*) FILTER (WHERE county_fips LIKE '37%'), 0 FROM dw.dim_block_group
UNION ALL SELECT 'NC population missing (2020 census 10,439,388)', 10439388 - SUM(population) FILTER (WHERE county_fips LIKE '37%'), 0 FROM dw.dim_block_group
UNION ALL SELECT 'ERs with no yearly visits', COUNT(*) FILTER (WHERE er_visits <= 0), 0 FROM rpt.scores
UNION ALL SELECT 'scores outside 0-100', COUNT(*) FILTER (WHERE score < 0 OR score > 100), 0 FROM rpt.scores
UNION ALL SELECT 'ERs with estimated or split visit counts', COUNT(*) FILTER (WHERE visits_estimated), 70 FROM rpt.scores;
