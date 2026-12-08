-- Q6: Industry inconsistency check using LOWER(TRIM(...)) grouping
-- Table: companies_dq_test
-- Explanation:
--   1. MySQL's default utf8mb4_unicode_ci collation treats 'Construction' = 'construction' = 'Construction ' as equal!
--   2. Using COUNT(DISTINCT BINARY industry) forces exact byte-level comparison so casing/space variants are exposed.
--   3. GROUP BY LOWER(TRIM(industry)) shows groups that collapse cleanly after normalization vs custom aliases ('it_services').

SELECT
    LOWER(TRIM(industry)) AS normalized_industry,
    COUNT(*) AS total_rows,
    COUNT(DISTINCT BINARY industry) AS raw_variant_count,
    GROUP_CONCAT(DISTINCT industry ORDER BY industry SEPARATOR ' | ') AS raw_variants
FROM companies_dq_test
WHERE industry IS NOT NULL
GROUP BY LOWER(TRIM(industry))
HAVING COUNT(DISTINCT BINARY industry) > 1
    OR normalized_industry IN ('it_services', 'it & services', 'info tech / services', 'marketing/ads', 'construction_services', 'construction & civil')
ORDER BY total_rows DESC
LIMIT 20;
