-- Q15: Injected defect detection rate per defect type (ground truth evaluation)
-- Tables: defect_log (dl), dq_rules (r), dq_flagged_rows (f)
-- Explanation:
--   1. Starts from defect_log (ground truth of all 23,000 planted defects).
--   2. LEFT JOINs dq_rules on target_defect_type, then LEFT JOINs dq_flagged_rows for run_tag = 'dq_test_100k'.
--   3. Any planted defect whose company_id was caught by its rule counts as detected; GROUP BY computes recall %.

SELECT
    dl.defect_type,
    COUNT(*) AS injected_count,
    SUM(CASE WHEN f.company_id IS NOT NULL THEN 1 ELSE 0 END) AS detected_count,
    ROUND(SUM(CASE WHEN f.company_id IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS detection_rate_pct
FROM defect_log dl
LEFT JOIN dq_rules r
    ON r.target_defect_type = dl.defect_type
LEFT JOIN dq_flagged_rows f
    ON f.run_tag = 'dq_test_100k'
   AND f.rule_id = r.rule_id
   AND f.company_id = dl.company_id
GROUP BY dl.defect_type
ORDER BY detection_rate_pct DESC, dl.defect_type;
