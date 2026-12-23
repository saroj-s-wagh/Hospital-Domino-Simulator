-- Irreplaceability Score, 0 to 100. Each part is the ER's percentile among North Carolina's ERs.
--   50%  people pushed more than 30 minutes from an ER
--   30%  average minutes added for the people it is nearest to
--   20%  yearly ER visits that would need a new home
CREATE OR REPLACE TABLE rpt.scores AS
WITH p AS (
  SELECT h.*, i.people_nearest, i.people_past_30, i.people_past_60, i.avg_added_minutes,
         PERCENT_RANK() OVER (ORDER BY i.people_past_30)    AS p_people,
         PERCENT_RANK() OVER (ORDER BY i.avg_added_minutes) AS p_minutes,
         PERCENT_RANK() OVER (ORDER BY h.er_visits)         AS p_visits
  FROM dw.dim_hospital h JOIN dw.fact_closure_impact i USING (hospital_key)
  WHERE h.state = 'NC'
), s AS (
  SELECT *, 100 * (0.5 * p_people + 0.3 * p_minutes + 0.2 * p_visits) AS score,
         100 * (0.5 * p_people + 0.3 * p_minutes) / 0.8               AS score_without_visits FROM p
)
SELECT * EXCLUDE (p_people, p_minutes, p_visits),
       people_past_30 >= 10000                                  AS critical,
       RANK() OVER (ORDER BY score DESC)                        AS rank_nc,
       RANK() OVER (ORDER BY score_without_visits DESC)         AS rank_without_visits,
       RANK() OVER (PARTITION BY is_rural ORDER BY score DESC)  AS rank_in_group
FROM s;

-- Before and after the ER list was corrected
CREATE OR REPLACE VIEW rpt.before_after AS
SELECT COALESCE(n.hospital_id, o.hospital_id) AS hospital_id, COALESCE(n.hospital_name, o.hospital_name) AS hospital_name, n.change,
       o.people_past_30 AS people_past_30_before, n.people_past_30 AS people_past_30_after,
       ROUND(o.avg_added_minutes, 1) AS added_minutes_before, ROUND(n.avg_added_minutes, 1) AS added_minutes_after,
       o.people_past_30 >= 10000 AS critical_before, n.critical AS critical_after
FROM rpt.scores n FULL JOIN stg.before_correction o USING (hospital_id);
