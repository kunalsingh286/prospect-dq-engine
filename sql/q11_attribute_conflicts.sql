-- Q11: Attribute conflicts on matched accounts (Master vs CRM)
-- Tables: raw_companies (m) INNER JOIN crm_accounts (c) on domain
-- Explanation:
--   1. INNER JOIN restricts to domains present in BOTH systems.
--   2. Checks industry mismatches and employee count discrepancies (handling NULLs safely via COALESCE).

SELECT
    COUNT(*) AS total_matched_rows,
    SUM(CASE WHEN COALESCE(LOWER(TRIM(m.industry)), '') <> COALESCE(LOWER(TRIM(c.industry)), '')
              AND COALESCE(m.employees, -1) = COALESCE(c.employees, -1) THEN 1 ELSE 0 END) AS industry_only_conflict,
    SUM(CASE WHEN COALESCE(LOWER(TRIM(m.industry)), '') = COALESCE(LOWER(TRIM(c.industry)), '')
              AND COALESCE(m.employees, -1) <> COALESCE(c.employees, -1) THEN 1 ELSE 0 END) AS size_only_conflict,
    SUM(CASE WHEN COALESCE(LOWER(TRIM(m.industry)), '') <> COALESCE(LOWER(TRIM(c.industry)), '')
              AND COALESCE(m.employees, -1) <> COALESCE(c.employees, -1) THEN 1 ELSE 0 END) AS both_conflict,
    SUM(CASE WHEN COALESCE(LOWER(TRIM(m.industry)), '') = COALESCE(LOWER(TRIM(c.industry)), '')
              AND COALESCE(m.employees, -1) = COALESCE(c.employees, -1) THEN 1 ELSE 0 END) AS clean_match
FROM raw_companies m
INNER JOIN crm_accounts c
    ON m.domain = c.domain
WHERE m.domain IS NOT NULL;
