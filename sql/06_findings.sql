-- "Critical" means at least 10,000 people would end up more than 30 minutes from an ER.
-- finding headline: How many ERs are critical
SELECT COUNT(*) AS ers, COUNT(*) FILTER (WHERE critical) AS critical, COUNT(*) FILTER (WHERE people_past_30 >= 50000) AS loss_50k,
       COUNT(*) FILTER (WHERE critical AND is_rural) AS critical_rural, COUNT(*) FILTER (WHERE is_rural) AS rural_ers, COUNT(*) FILTER (WHERE people_past_30 = 0) AS no_loss FROM rpt.scores;
-- finding top_25: The 25 highest scores
SELECT rank_nc, hospital_name, city, county_name, is_rural, ROUND(score, 1) AS score, people_past_30, ROUND(avg_added_minutes, 1) AS added_minutes, er_visits, visits_basis, rank_without_visits FROM rpt.scores ORDER BY rank_nc LIMIT 25;
-- finding rural_vs_city: Rural against city ERs
SELECT CASE WHEN is_rural THEN 'Rural' ELSE 'City' END AS area, COUNT(*) AS ers, COUNT(*) FILTER (WHERE critical) AS critical, ROUND(MEDIAN(avg_added_minutes), 1) AS median_added_minutes FROM rpt.scores GROUP BY 1 ORDER BY 1;
-- finding biggest_corrections: ERs whose result changed most when the ER list was corrected
SELECT * FROM rpt.before_after WHERE people_past_30_before IS NOT NULL ORDER BY ABS(people_past_30_before - people_past_30_after) DESC LIMIT 25;
-- finding added_critical_ers: Added ERs that are critical themselves
SELECT hospital_name, city, people_past_30, ROUND(avg_added_minutes, 1) AS added_minutes FROM rpt.scores WHERE change = 'added' AND critical ORDER BY people_past_30 DESC;
-- finding access_today: How far NC residents live from an ER today
SELECT SUM(population) AS people, SUM(population) FILTER (WHERE d.minutes <= 30) AS within_30, SUM(population) FILTER (WHERE d.minutes IS NULL OR d.minutes > 30) AS beyond_30,
       SUM(population) FILTER (WHERE d.minutes IS NULL OR d.minutes > 60) AS beyond_60 FROM dw.dim_block_group b LEFT JOIN dw.fact_drive_time d ON d.bg_key = b.bg_key AND d.nearness = 1 WHERE b.county_fips LIKE '37%';
-- finding drive_time_sensitivity: Critical ERs if every drive were shorter or longer
WITH r AS (SELECT bg_key, hospital_key, minutes, nearness, LEAD(minutes) OVER (PARTITION BY bg_key ORDER BY nearness) AS nxt FROM dw.fact_drive_time),
f AS (SELECT * FROM (VALUES (0.85), (0.9), (1.0), (1.1), (1.15)) t(drive_factor)),
x AS (SELECT drive_factor, hospital_key, SUM(population) AS people FROM r JOIN dw.dim_block_group USING (bg_key) CROSS JOIN f
      WHERE nearness = 1 AND minutes * drive_factor <= 30 AND COALESCE(nxt * drive_factor, 90) > 30 GROUP BY ALL)
SELECT drive_factor, COUNT(*) FILTER (WHERE people >= 10000) AS critical FROM x JOIN rpt.scores USING (hospital_key) GROUP BY 1 ORDER BY 1;
