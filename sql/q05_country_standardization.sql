-- Q5: Country standardization using CASE WHEN
-- Table: companies_dq_test
-- Explanation:
--   1. LOWER(TRIM(country)) normalizes casing and leading/trailing spaces (e.g., 'United States ' -> 'united states').
--   2. CASE WHEN maps country abbreviations ('us', 'usa', 'u.s.a.') to the canonical label 'united states'.
--   3. Grouping by raw vs standardized shows how fragmented labels collapse cleanly.

SELECT
    country AS raw_country,
    CASE
        WHEN LOWER(TRIM(country)) IN ('us', 'usa', 'u.s.', 'u.s.a.', 'united states') THEN 'united states'
        WHEN LOWER(TRIM(country)) IN ('uk', 'u.k.', 'great britain', 'united kingdom') THEN 'united kingdom'
        ELSE LOWER(TRIM(country))
    END AS standardized_country,
    COUNT(*) AS row_count
FROM companies_dq_test
WHERE LOWER(TRIM(country)) IN ('us', 'usa', 'u.s.', 'u.s.a.', 'united states', 'uk', 'u.k.', 'united kingdom')
GROUP BY raw_country, standardized_country
ORDER BY standardized_country, row_count DESC;
