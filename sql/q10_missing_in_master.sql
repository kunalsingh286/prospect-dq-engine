-- Q10: CRM accounts missing in Company Master
-- Tables: crm_accounts (c) LEFT JOIN raw_companies (m) on normalized domain
-- Explanation:
--   1. Reverses the LEFT JOIN from Q9 to keep all CRM accounts.
--   2. WHERE m.company_id IS NULL surfaces CRM-only accounts (e.g., manually added by reps without vendor master backing).

SELECT
    COUNT(*) AS missing_in_master_count
FROM crm_accounts c
LEFT JOIN raw_companies m
    ON c.domain = m.domain
WHERE m.company_id IS NULL;
