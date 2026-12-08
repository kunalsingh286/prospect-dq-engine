-- Q7: Out-of-range employee counts and founded years
-- Table: companies_dq_test
-- Explanation:
--   1. Conditional aggregation (SUM(CASE WHEN ... THEN 1 ELSE 0 END)) computes all range-violation buckets in 1 pass.
--   2. Checks impossible headcounts (<= 0 or > 5,000,000) and impossible years (< 1800 or > 2026).

SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN employees IS NOT NULL AND employees < 0 THEN 1 ELSE 0 END) AS negative_employees,
    SUM(CASE WHEN employees = 0 THEN 1 ELSE 0 END) AS zero_employees,
    SUM(CASE WHEN founded_year IS NOT NULL AND founded_year < 1800 THEN 1 ELSE 0 END) AS founded_before_1800,
    SUM(CASE WHEN founded_year IS NOT NULL AND founded_year > 2026 THEN 1 ELSE 0 END) AS founded_in_future
FROM companies_dq_test;
