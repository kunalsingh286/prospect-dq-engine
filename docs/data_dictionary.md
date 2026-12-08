# Data Dictionary

> Confirmed against the `1,000,000`-row sample of `peopledatalabssf/free-7-million-company-dataset` (`companies_sorted.csv`, `7,173,426` total rows).

---

## 1. Raw / Bronze Table: `raw_companies` (MySQL) & `bronze_companies` (Spark)

| Column Name | MySQL Type | Spark Type | Raw CSV Header | Definition |
| --- | --- | --- | --- | --- |
| `company_id` | `BIGINT` (PK) | `BIGINT` | *(generated)* | Deterministic surrogate key (`1..1,000,000`) assigned during sampling (`seed=42`) |
| `source_id` | `BIGINT` | `BIGINT` | *(col 0, unnamed)* | Original row index from `companies_sorted.csv` |
| `name` | `VARCHAR(512)` | `STRING` | `name` | Raw lowercased company name |
| `domain` | `VARCHAR(255)` | `STRING` | `domain` | Raw website domain (indexed in MySQL `idx_domain`) |
| `founded_year` | `INT` | `INT` | `year founded` | Year company was founded (parsed from float string e.g. `1911.0`) |
| `industry` | `VARCHAR(255)` | `STRING` | `industry` | Raw industry label (`148` distinct canonical values) |
| `size_range` | `VARCHAR(64)` | `STRING` | `size range` | Raw employee size bucket (`1 - 10`, `11 - 50`, ..., `10001+`) |
| `locality` | `VARCHAR(255)` | `STRING` | `locality` | Raw city/state/country string |
| `country` | `VARCHAR(120)` | `STRING` | `country` | Raw country label (indexed in MySQL `idx_country`) |
| `linkedin_url` | `VARCHAR(512)` | `STRING` | `linkedin url` | Company LinkedIn slug |
| `employees` | `INT` | `INT` | `current employee estimate` | Current employee estimate (`0` in `20.32%` of raw rows) |
| `total_employees` | `INT` | `INT` | `total employee estimate` | Historical total employee estimate |

---

## 2. DQ Testing & Reconciliation Tables (MySQL)

| Table | Rows | Key Columns & Purpose |
| --- | ---: | --- |
| `column_profile` | 11 | `column_name`, `null_count`, `null_pct`, `distinct_count`, `top_values_json`, `numeric_stats_json` |
| `companies_dq_test` | 100,000 | Copy of `95,000` sample rows + `5,000` injected dupes + `18,000` in-place corruptions |
| `defect_log` | 23,000 | `log_id`, `company_id`, `defect_type`, `original_value`, `injected_value` (ground truth across 8 defect types) |
| `dq_rules` | 16 | `rule_id`, `rule_name`, `dimension`, `severity`, `target_defect_type`, `sql_query` |
| `dq_results` | 32 | `run_tag` (`raw_1m` / `dq_test_100k`), `rule_id`, `failing_rows`, `fail_pct`, `sample_company_ids`, `exec_seconds` |
| `dq_flagged_rows` | — | `(run_tag, rule_id, company_id)` enabling SQL detection-rate joins (`q15`) |
| `crm_accounts` | 200,000 | `crm_id`, `domain`, `account_name`, `industry`, `country`, `employees`, `crm_updated_at` (`180k` matched, `20k` CRM-only) |

---

## 3. Silver Tables: `silver_companies` & `silver_quarantine` (Spark Parquet)

`silver_companies` (`768,458` rows) holds deduplicated, valid-domain prospects; `silver_quarantine` (`230,563` rows) retains rows with `NULL` (`230,054`) or malformed (`509`) domains for auditability.

| Column Name | Spark Type | Source | Transformation / DQ Rule |
| --- | --- | --- | --- |
| `company_id` | `BIGINT` | `bronze_companies` | Survivor row ID chosen per `norm_domain` |
| `norm_domain` | `STRING` | `domain` | Lowercased, trimmed, stripped of `http(s)://`, `www.`, and path suffixes |
| `company_name` | `STRING` | `name` | Trimmed company name |
| `std_country` | `STRING` | `country` | Mapped (`us`/`usa`/`u.s.a.` → `united states`, `uk`/`u.k.` → `united kingdom`, else `LOWER(TRIM)`) |
| `std_industry` | `STRING` | `industry` | Lowercased and trimmed |
| `employees_clean` | `INT` | `employees` | Values `<= 0` or `> 5,000,000` set to `NULL` |
| `founded_year_clean` | `INT` | `founded_year` | Values `< 1800` or `> 2026` set to `NULL` |
| `is_valid_domain` | `BOOLEAN` | `norm_domain` | Validated via `RLIKE` domain pattern |
| `completeness_score` | `DOUBLE` | Derived | Fraction (`0.0–1.0`) of the 6 core cleaned fields populated |

**Survivorship Rule:** `ROW_NUMBER() OVER (PARTITION BY norm_domain ORDER BY employees_clean DESC NULLS LAST, completeness_score DESC, company_id ASC) = 1`.

---

## 4. Gold Table: `gold_prospects` (`768,458` rows, Parquet Partitioned by `std_country`)

| Column Name | Spark Type | Source | Business Rule / Calculation |
| --- | --- | --- | --- |
| `company_id` | `BIGINT` | `silver_companies` | Unique surviving prospect ID |
| `norm_domain` | `STRING` | `silver_companies` | Unique normalized business domain |
| `company_name` | `STRING` | `silver_companies` | Standardized company name |
| `std_country` | `STRING` | `silver_companies` | Partition column (`unknown` if null) |
| `std_industry` | `STRING` | `silver_companies` | Standardized industry (`unknown` if null) |
| `employees_clean` | `INT` | `silver_companies` | Validated employee count |
| `size_band` | `STRING` | `employees_clean` | `Enterprise (501+)`, `Mid-Market (51-500)`, `Small (11-50)`, `Micro (1-10)`, `Unknown` |
| `company_age` | `INT` | `founded_year_clean` | `2026 - founded_year_clean` |
| `completeness_score` | `DOUBLE` | `silver_companies` | `0.0` to `1.0` |
| `prospect_priority_score` | `DOUBLE` | Derived | `0–100` score: Size (`35`) + Industry Fit (`25`) + Completeness (`25`) + Company Age (`15`) |
| `priority_tier` | `STRING` | `prospect_priority_score` | `Tier 1 (High)` `>= 75`, `Tier 2 (Medium)` `50–74.99`, `Tier 3 (Low)` `< 50` |
