"""Create and populate dq_rules (16 rules), dq_results, and ref_industries metadata tables."""

from db import get_connection

CREATE_REF_INDUSTRIES_SQL = """
CREATE TABLE ref_industries (
    industry VARCHAR(255) NOT NULL PRIMARY KEY
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

CREATE_DQ_RULES_SQL = """
CREATE TABLE dq_rules (
    rule_id VARCHAR(32) NOT NULL PRIMARY KEY,
    rule_name VARCHAR(120) NOT NULL,
    dimension VARCHAR(32) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    target_defect_type VARCHAR(64) NULL,
    description VARCHAR(255) NOT NULL,
    sql_query TEXT NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

CREATE_DQ_RESULTS_SQL = """
CREATE TABLE dq_results (
    result_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    run_tag VARCHAR(64) NOT NULL,
    target_table VARCHAR(64) NOT NULL,
    rule_id VARCHAR(32) NOT NULL,
    total_rows BIGINT NOT NULL,
    failing_rows BIGINT NOT NULL,
    fail_pct DECIMAL(6, 2) NOT NULL,
    sample_company_ids VARCHAR(255) NULL,
    exec_seconds DECIMAL(8, 3) NOT NULL,
    executed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_dq_res_run (run_tag, target_table)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

# Every sql_query uses {table} placeholder and returns failing company_id values.
RULES = [
    (
        "R01",
        "Missing Company Name",
        "Completeness",
        "HIGH",
        None,
        "Company name must not be NULL or blank",
        "SELECT company_id FROM {table} WHERE name IS NULL OR TRIM(name) = ''",
    ),
    (
        "R02",
        "Missing Domain",
        "Completeness",
        "HIGH",
        "missing_domain",
        "Website domain is required for commercial prospecting",
        "SELECT company_id FROM {table} WHERE domain IS NULL OR TRIM(domain) = ''",
    ),
    (
        "R03",
        "Missing Industry",
        "Completeness",
        "MEDIUM",
        None,
        "Industry classification should be populated",
        "SELECT company_id FROM {table} WHERE industry IS NULL OR TRIM(industry) = ''",
    ),
    (
        "R04",
        "Missing Country",
        "Completeness",
        "MEDIUM",
        None,
        "Country is required for territory routing",
        "SELECT company_id FROM {table} WHERE country IS NULL OR TRIM(country) = ''",
    ),
    (
        "R05",
        "Missing Founded Year",
        "Completeness",
        "LOW",
        None,
        "Founded year enables company age scoring",
        "SELECT company_id FROM {table} WHERE founded_year IS NULL",
    ),
    (
        "R06",
        "Invalid Domain Format",
        "Validity",
        "HIGH",
        "invalid_domain",
        "Domain must have no spaces, at least one dot, and a valid alphabetic TLD",
        "SELECT company_id FROM {table} WHERE domain IS NOT NULL AND TRIM(domain) <> '' "
        "AND LOWER(TRIM(domain)) NOT REGEXP '^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\\\\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*\\\\.[a-z]{2,15}$'",
    ),
    (
        "R07",
        "Invalid LinkedIn URL",
        "Validity",
        "LOW",
        None,
        "LinkedIn URL should contain linkedin.com/company/",
        "SELECT company_id FROM {table} WHERE linkedin_url IS NOT NULL AND linkedin_url NOT LIKE '%linkedin.com/company/%'",
    ),
    (
        "R08",
        "Impossible Employee Count",
        "Validity",
        "HIGH",
        "impossible_size",
        "Current employees must be > 0 and <= 5,000,000",
        "SELECT company_id FROM {table} WHERE employees IS NOT NULL AND (employees <= 0 OR employees > 5000000)",
    ),
    (
        "R09",
        "Impossible Founded Year",
        "Timeliness",
        "MEDIUM",
        "impossible_year",
        "Founded year must fall between 1800 and 2026",
        "SELECT company_id FROM {table} WHERE founded_year IS NOT NULL AND (founded_year < 1800 OR founded_year > 2026)",
    ),
    (
        "R10",
        "Exact Duplicate (Domain + Name)",
        "Uniqueness",
        "HIGH",
        "exact_duplicate",
        "Flags extra rows sharing identical normalized domain and name (beyond survivor)",
        "SELECT company_id FROM ("
        "  SELECT company_id, ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(domain)), LOWER(TRIM(name)) ORDER BY company_id ASC) AS rn "
        "  FROM {table} WHERE domain IS NOT NULL AND name IS NOT NULL"
        ") t WHERE rn > 1",
    ),
    (
        "R11",
        "Duplicate Domain (All)",
        "Uniqueness",
        "HIGH",
        None,
        "Flags extra rows sharing the same normalized domain (beyond highest-employee survivor)",
        "SELECT company_id FROM ("
        "  SELECT company_id, ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(domain)) ORDER BY employees DESC, company_id ASC) AS rn "
        "  FROM {table} WHERE domain IS NOT NULL"
        ") t WHERE rn > 1",
    ),
    (
        "R12",
        "Near Duplicate (Same Domain, Different Name)",
        "Uniqueness",
        "MEDIUM",
        "near_duplicate",
        "Flags extra rows sharing domain where company name spelling differs from survivor",
        "SELECT company_id FROM ("
        "  SELECT company_id, LOWER(TRIM(name)) AS nm, "
        "         FIRST_VALUE(LOWER(TRIM(name))) OVER (PARTITION BY LOWER(TRIM(domain)) ORDER BY company_id ASC) AS keep_nm, "
        "         ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(domain)) ORDER BY company_id ASC) AS rn "
        "  FROM {table} WHERE domain IS NOT NULL AND name IS NOT NULL"
        ") t WHERE rn > 1 AND nm <> keep_nm",
    ),
    (
        "R13",
        "Inconsistent Country Format",
        "Consistency",
        "MEDIUM",
        "inconsistent_country",
        "Country must be canonical lowercase without abbreviations (US, USA, U.S.A.) or trailing spaces",
        "SELECT company_id FROM {table} WHERE country IS NOT NULL AND ("
        "BINARY country <> BINARY LOWER(TRIM(country)) "
        "OR LOWER(TRIM(country)) REGEXP '^(us|usa|u\\\\.s\\\\.|u\\\\.s\\\\.a\\\\.|uk|u\\\\.k\\\\.)$')",
    ),
    (
        "R14",
        "Inconsistent Industry Label",
        "Consistency",
        "MEDIUM",
        "inconsistent_industry",
        "Industry must match canonical lowercase PDL taxonomy without stray punctuation/casing",
        "SELECT t.company_id FROM {table} t "
        "LEFT JOIN ref_industries r ON BINARY t.industry = BINARY r.industry "
        "WHERE t.industry IS NOT NULL AND (r.industry IS NULL OR BINARY t.industry <> BINARY LOWER(TRIM(t.industry)))",
    ),
    (
        "R15",
        "Size Range vs Employees Mismatch",
        "Consistency",
        "LOW",
        None,
        "Size range '1 - 10' should not have employees > 10 or <= 0",
        "SELECT company_id FROM {table} WHERE size_range = '1 - 10' AND (employees <= 0 OR employees > 10)",
    ),
    (
        "R16",
        "Current Employees Exceed Total",
        "Consistency",
        "LOW",
        None,
        "Current employee estimate should not exceed total employee estimate",
        "SELECT company_id FROM {table} WHERE employees IS NOT NULL AND total_employees IS NOT NULL AND employees > total_employees",
    ),
]


def main() -> None:
    conn = get_connection(autocommit=False)
    try:
        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS ref_industries;")
            cur.execute(CREATE_REF_INDUSTRIES_SQL)
            cur.execute(
                "INSERT IGNORE INTO ref_industries (industry) "
                "SELECT DISTINCT LOWER(TRIM(industry)) FROM raw_companies WHERE industry IS NOT NULL;"
            )

            cur.execute("DROP TABLE IF EXISTS dq_rules;")
            cur.execute("DROP TABLE IF EXISTS dq_results;")
            cur.execute(CREATE_DQ_RULES_SQL)
            cur.execute(CREATE_DQ_RESULTS_SQL)

            cur.executemany(
                "INSERT INTO dq_rules (rule_id, rule_name, dimension, severity, target_defect_type, description, sql_query) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                RULES,
            )
            cur.execute("SELECT COUNT(*) AS cnt FROM ref_industries;")
            ref_cnt = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM dq_rules;")
            rule_cnt = cur.fetchone()["cnt"]
        conn.commit()
        print(f"ref_industries: {ref_cnt} canonical industries | dq_rules registered: {rule_cnt}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
