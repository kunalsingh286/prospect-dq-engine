-- Q4: Invalid domain format check using REGEXP
-- Table: companies_dq_test (100,000 rows with planted defects)
-- Explanation:
--   1. Exclude NULL/blank domains (those belong to completeness rule R02, not format validity R06).
--   2. REGEXP validates: alphanumeric labels separated by dots, ending in a 2-15 letter TLD (no spaces, no numeric TLDs).
--   3. Note: In Spark SQL (Hive-style), REGEXP is written as RLIKE.

SELECT
    company_id,
    name,
    domain
FROM companies_dq_test
WHERE domain IS NOT NULL
  AND TRIM(domain) <> ''
  AND LOWER(TRIM(domain)) NOT REGEXP '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*\\.[a-z]{2,15}$'
LIMIT 20;
