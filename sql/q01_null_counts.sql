-- HAND Task 1: Null count per core column
-- Table: raw_companies (1,000,000 rows)
-- Explanation: COUNT(*) counts all rows; COUNT(col) skips NULLs.
-- Subtracting COUNT(col) from COUNT(*) gives the exact NULL count per column in a single table scan.

SELECT
    COUNT(*) AS total_rows,
    COUNT(*) - COUNT(name) AS null_name,
    COUNT(*) - COUNT(domain) AS null_domain,
    COUNT(*) - COUNT(industry) AS null_industry,
    COUNT(*) - COUNT(country) AS null_country,
    COUNT(*) - COUNT(employees) AS null_employees,
    COUNT(*) - COUNT(founded_year) AS null_founded_year
FROM raw_companies;
