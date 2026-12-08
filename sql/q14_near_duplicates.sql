-- Q14: Near duplicates via self-join on same domain with different company name spelling
-- Table: companies_dq_test (aliased as a and b)
-- Explanation:
--   1. Joins the table to itself on matching non-null domain.
--   2. a.company_id < b.company_id prevents pairing a row with itself and avoids mirrored (A,B)/(B,A) pairs.
--   3. LOWER(TRIM(a.name)) <> LOWER(TRIM(b.name)) isolates name variants sharing one domain.

SELECT
    a.domain,
    a.company_id AS id_a,
    a.name AS name_a,
    b.company_id AS id_b,
    b.name AS name_b
FROM companies_dq_test a
INNER JOIN companies_dq_test b
    ON LOWER(TRIM(a.domain)) = LOWER(TRIM(b.domain))
   AND a.company_id < b.company_id
WHERE a.domain IS NOT NULL
  AND LOWER(TRIM(a.name)) <> LOWER(TRIM(b.name))
LIMIT 20;
