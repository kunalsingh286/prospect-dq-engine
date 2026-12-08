-- Q3: Deduplicate on normalized domain using ROW_NUMBER() survivorship rule
-- Table: raw_companies (1,000,000 rows)
-- Survivorship rule: Keep the row with the highest current employee estimate (tie-break by lowest company_id).
-- Explanation:
--   1. CTE 'ranked' assigns rn = 1 to the winning survivor per non-null normalized domain.
--   2. Window function ROW_NUMBER() keeps full row context (unlike GROUP BY) so we can keep/drop exact rows.
--   3. Filtering WHERE rn = 1 reduces non-null domain rows to 1 unique survivor per domain.

WITH ranked AS (
    SELECT
        company_id,
        LOWER(TRIM(domain)) AS norm_domain,
        employees,
        ROW_NUMBER() OVER (
            PARTITION BY LOWER(TRIM(domain))
            ORDER BY employees DESC, company_id ASC
        ) AS rn
    FROM raw_companies
    WHERE domain IS NOT NULL AND TRIM(domain) <> ''
)
SELECT
    COUNT(*) AS non_null_domain_rows,
    SUM(CASE WHEN rn = 1 THEN 1 ELSE 0 END) AS surviving_unique_domains,
    SUM(CASE WHEN rn > 1 THEN 1 ELSE 0 END) AS duplicate_rows_removed,
    ROUND(SUM(CASE WHEN rn > 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 4) AS duplicate_rate_pct
FROM ranked;
