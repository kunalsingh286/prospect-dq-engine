-- HAND Task 2: Top 10 duplicate domains
-- Table: raw_companies (1,000,000 rows, indexed on domain)
-- Explanation:
--   1. WHERE domain IS NOT NULL filters out missing domains BEFORE grouping (uses index / avoids a massive NULL bucket).
--   2. GROUP BY domain collapses rows sharing the same domain into one group per domain.
--   3. HAVING COUNT(*) > 1 filters AFTER grouping to keep only duplicated domains.
--   4. ORDER BY row_count DESC surfaces the worst offenders first.

SELECT
    domain,
    COUNT(*) AS row_count
FROM raw_companies
WHERE domain IS NOT NULL
GROUP BY domain
HAVING COUNT(*) > 1
ORDER BY row_count DESC, domain ASC
LIMIT 10;
