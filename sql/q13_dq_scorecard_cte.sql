-- Q13: DQ Scorecard inside a CTE showing failing and passing rates per rule
-- Tables: dq_results (res) JOIN dq_rules (r)
-- Explanation:
--   1. CTE 'scorecard' calculates pass_pct = 100 - fail_pct for the 1M-row raw_companies run.
--   2. Ordering by severity priority and fail_pct highlights the highest-impact quality gaps first.

WITH scorecard AS (
    SELECT
        r.rule_id,
        r.rule_name,
        r.dimension,
        r.severity,
        res.total_rows,
        res.failing_rows,
        res.fail_pct,
        ROUND(100.0 - res.fail_pct, 2) AS pass_pct,
        res.sample_company_ids
    FROM dq_results res
    INNER JOIN dq_rules r ON res.rule_id = r.rule_id
    WHERE res.run_tag = 'raw_1m'
)
SELECT *
FROM scorecard
ORDER BY FIELD(severity, 'HIGH', 'MEDIUM', 'LOW'), fail_pct DESC;
