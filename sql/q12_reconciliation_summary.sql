-- Q12: Unified reconciliation summary by mismatch class using UNION ALL
-- Tables: raw_companies (m) and crm_accounts (c)
-- Explanation:
--   1. Combines all 4 reconciliation outcomes (Missing in CRM, Missing in Master, Attribute Conflict, Clean Match) into one table.
--   2. UNION ALL avoids expensive deduplication passes because the 4 classes are mutually exclusive.

SELECT 'missing_in_crm' AS recon_class, COUNT(*) AS record_count
FROM raw_companies m
LEFT JOIN crm_accounts c ON m.domain = c.domain
WHERE m.domain IS NOT NULL AND c.crm_id IS NULL

UNION ALL

SELECT 'missing_in_master' AS recon_class, COUNT(*) AS record_count
FROM crm_accounts c
LEFT JOIN raw_companies m ON c.domain = m.domain
WHERE m.company_id IS NULL

UNION ALL

SELECT 'attribute_conflict' AS recon_class, COUNT(*) AS record_count
FROM raw_companies m
INNER JOIN crm_accounts c ON m.domain = c.domain
WHERE m.domain IS NOT NULL
  AND (COALESCE(LOWER(TRIM(m.industry)), '') <> COALESCE(LOWER(TRIM(c.industry)), '')
       OR COALESCE(m.employees, -1) <> COALESCE(c.employees, -1))

UNION ALL

SELECT 'clean_match' AS recon_class, COUNT(*) AS record_count
FROM raw_companies m
INNER JOIN crm_accounts c ON m.domain = c.domain
WHERE m.domain IS NOT NULL
  AND COALESCE(LOWER(TRIM(m.industry)), '') = COALESCE(LOWER(TRIM(c.industry)), '')
  AND COALESCE(m.employees, -1) = COALESCE(c.employees, -1);
