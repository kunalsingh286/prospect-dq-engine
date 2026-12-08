-- Q9: Master records missing in CRM
-- Tables: raw_companies (m) LEFT JOIN crm_accounts (c) on normalized domain
-- Explanation:
--   1. LEFT JOIN preserves every non-null domain row from raw_companies.
--   2. Filtering WHERE c.crm_id IS NULL isolates master companies that have no matching account in CRM.

SELECT
    COUNT(*) AS missing_in_crm_count
FROM raw_companies m
LEFT JOIN crm_accounts c
    ON m.domain = c.domain
WHERE m.domain IS NOT NULL
  AND c.crm_id IS NULL;
