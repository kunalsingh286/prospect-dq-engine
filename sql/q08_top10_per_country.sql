-- Q8: Top 10 companies by employee count per country using DENSE_RANK()
-- Table: raw_companies
-- Explanation:
--   1. DENSE_RANK() partitions rows by country and ranks companies descending by employees.
--   2. Unlike ROW_NUMBER(), DENSE_RANK() handles ties fairly without skipping rank numbers.
--   3. Filtering WHERE rnk <= 10 inside an outer query works because window functions cannot go in WHERE directly.

WITH ranked_by_country AS (
    SELECT
        country,
        company_id,
        name,
        domain,
        industry,
        employees,
        DENSE_RANK() OVER (
            PARTITION BY country
            ORDER BY employees DESC, company_id ASC
        ) AS country_rank
    FROM raw_companies
    WHERE country IS NOT NULL
      AND country IN ('united states', 'united kingdom', 'india', 'canada')
      AND employees > 0
)
SELECT
    country,
    country_rank,
    name,
    domain,
    industry,
    employees
FROM ranked_by_country
WHERE country_rank <= 10
ORDER BY country, country_rank;
