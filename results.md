# Project Results Log

> **Rule:** Every metric below is recorded directly from real command and SQL outputs. Never invent or extrapolate numbers.

---

## Block 1: Setup, 1M-Row Load & Profiling

| Metric | Value | Source |
| --- | --- | --- |
| Raw CSV total rows | `7,173,426` | `src/load_mysql.py` (`companies_sorted.csv`) |
| Sampled rows (`seed=42`) | `1,000,000` | `src/load_mysql.py` (`companies_1m_sample.csv`) |
| `raw_companies` MySQL row count | `1,000,000` | `SELECT COUNT(*) FROM raw_companies` |
| Sample CSV creation time | `31.55s` | `src/load_mysql.py` |
| MySQL bulk load time | `33.12s` | `src/load_mysql.py` |
| Index creation time (`domain`, `country`) | `29.48s` | `src/load_mysql.py` |
| Total load pipeline time | `94.16s` | `src/load_mysql.py` |
| Profiling execution time | `66.44s` | `src/profile_data.py` |

### Column Profile (`raw_companies`, 1,000,000 rows)

| Column | Kind | Null Count | Null % | Distinct Count | Top Value / Range |
| --- | --- | ---: | ---: | ---: | --- |
| `source_id` | numeric | 0 | 0.00% | 1,000,000 | min `0`, max `7,173,421`, avg `3,587,236.19` |
| `name` | text | 0 | 0.00% | 995,868 | `autonomo` (12), `independent` (10) |
| `domain` | text | 230,054 | 23.01% | 768,966 | `filter-comunicacion.com` (3), `asia.com` (3) |
| `founded_year` | numeric | 503,371 | 50.34% | 222 | min `1789`, max `2022`, avg `2001.77` |
| `industry` | text | 40,325 | 4.03% | 148 | `information technology and services` (62,814) |
| `size_range` | text | 0 | 0.00% | 8 | `1 - 10` (778,283), `11 - 50` (157,601) |
| `locality` | text | 349,572 | 34.96% | 46,044 | `london, greater london, united kingdom` (12,234) |
| `country` | text | 327,326 | 32.73% | 225 | `united states` (317,799), `united kingdom` (71,046) |
| `linkedin_url` | text | 0 | 0.00% | 999,937 | max freq 2 (63 duplicate URLs) |
| `employees` | numeric | 0 | 0.00% | 2,138 | min `0` (203,247 rows), max `274,047`, avg `14.45` |
| `total_employees` | numeric | 0 | 0.00% | 3,349 | min `1`, max `716,906`, avg `33.98` |

### Block 1 SQL Queries (Q1–Q2)
- **Q1 (`sql/q01_null_counts.sql`, `2.32s`):** `total_rows = 1,000,000`, `null_name = 0`, `null_domain = 230,054`, `null_industry = 40,325`, `null_country = 327,326`, `null_employees = 0`, `null_founded_year = 503,371`.
- **Q2 (`sql/q02_duplicate_domains.sql`, `0.37s` via `idx_domain`):** Top duplicated domains: `asia.com` (3), `filter-comunicacion.com` (3), `vodamail.co.za` (3), followed by `1337gamedesign.com`, `1sourceaccounting.com`, `2wcom.com`, `360degreesearch.com`, `4brand.pl`, `860wgul.com`, `a-research.com.au` (2 each).

---

## Block 2: DQ Rules, Defect Injection & CRM Extract

| Metric | Value | Source |
| --- | --- | --- |
| `companies_dq_test` total rows | `100,000` | `src/inject_defects.py` (`16.75s`) |
| `defect_log` total planted defects | `23,000` (8 types) | `src/inject_defects.py` |
| `crm_accounts` total rows | `200,000` (`180k` matched, `20k` CRM-only, `35k` conflicts) | `src/generate_crm.py` (`10.41s`) |
| Canonical industries (`ref_industries`) | `148` | `src/setup_dq_rules.py` |
| Registered DQ rules (`dq_rules`) | `16` (5 dimensions) | `src/setup_dq_rules.py` |

### Block 2 SQL Queries (Q3–Q7)
- **Q3 (`sql/q03_dedupe_survivorship.sql`, `27.71s`):** `769,946` non-null domain rows → `768,966` surviving unique domains (`980` duplicate rows removed, `0.1273%` duplicate rate).
- **Q4 (`sql/q04_invalid_domains.sql`, `0.03s`):** Sampled 20 malformed domains (`.123` TLD, missing dots, spaces).
- **Q5 (`sql/q05_country_standardization.sql`, `0.10s`):** `US` (`1,000`), `USA` (`1,000`), `U.S.A.` (`1,000`), and `united states` (`32,241`, including `1,000` `'United States '` folded by MySQL PAD SPACE collation) standardized to `united states`.
- **Q6 (`sql/q06_industry_inconsistency.sql`, `0.39s`):** Exposed `8` unstandardized industry groups.
- **Q7 (`sql/q07_out_of_range.sql`, `0.04s`):** Out of `100,000` test rows: `1,500` negative employees, `500` zero employees, `1,000` founded `< 1800`, `1,000` founded `> 2026`.

---

## Block 3: Rule Runner, Detection Rate & Reconciliation

**Full 16-rule DQ Suite (`src/run_dq.py`) runtime:** `252.33s` across `raw_1m` (`1,000,000` rows) + `dq_test_100k` (`100,000` rows).

### `raw_companies` (1M) DQ Scorecard (`sql/q13_dq_scorecard_cte.sql`, `0.02s`)

| Rule ID | Rule Name | Dimension | Severity | Failing Rows | Fail % | Run Time |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `R01` | Missing Company Name | Completeness | HIGH | 0 | 0.00% | 7.79s |
| `R02` | Missing Domain | Completeness | HIGH | 230,054 | 23.01% | 2.82s |
| `R03` | Missing Industry | Completeness | MEDIUM | 40,325 | 4.03% | 1.36s |
| `R04` | Missing Country | Completeness | MEDIUM | 327,326 | 32.73% | 5.36s |
| `R05` | Missing Founded Year | Completeness | LOW | 503,371 | 50.34% | 13.38s |
| `R06` | Invalid Domain Format | Validity | HIGH | 509 | 0.05% | 1.69s |
| `R07` | Invalid LinkedIn URL | Validity | LOW | 0 | 0.00% | 4.67s |
| `R08` | Impossible Employee Count | Validity | HIGH | 203,247 | 20.32% | 3.68s |
| `R09` | Impossible Founded Year | Timeliness | MEDIUM | 1 | 0.00% | 0.71s |
| `R10` | Exact Duplicate (Domain + Name) | Uniqueness | HIGH | 45 | 0.00% | 84.80s |
| `R11` | Duplicate Domain (All) | Uniqueness | HIGH | 980 | 0.10% | 35.05s |
| `R12` | Near Duplicate (Same Domain, Different Name) | Uniqueness | MEDIUM | 935 | 0.09% | 44.07s |
| `R13` | Inconsistent Country Format | Consistency | MEDIUM | 6 | 0.00% | 0.80s |
| `R14` | Inconsistent Industry Label | Consistency | MEDIUM | 0 | 0.00% | 1.21s |
| `R15` | Size Range vs Employees Mismatch | Consistency | LOW | 203,247 | 20.32% | 13.30s |
| `R16` | Current Employees Exceed Total | Consistency | LOW | 0 | 0.00% | 1.45s |

### Ground-Truth Defect Detection Rate (`sql/q15_detection_rate.sql`, `0.06s`)
- **Overall:** `23,000 / 23,000` (`100.00%`) across all 8 defect types (`exact_duplicate`: 2,000/2,000; `near_duplicate`: 3,000/3,000; `missing_domain`: 3,000/3,000; `invalid_domain`: 3,000/3,000; `inconsistent_country`: 4,000/4,000; `inconsistent_industry`: 4,000/4,000; `impossible_size`: 2,000/2,000; `impossible_year`: 2,000/2,000).

### Master vs. CRM Reconciliation (`sql/q09`–`q12`, `4.41s`)
- `missing_in_crm`: `589,908` (`1.79s`)
- `missing_in_master`: `20,000` (`0.53s`)
- `attribute_conflict`: `35,026` (`1.41s`: `15,019` industry-only, `15,004` size-only, `5,003` both)
- `clean_match`: `145,014`
- **Near Duplicates Self-Join (`sql/q14_near_duplicates.sql`, `12.87s`):** Verified 20 sample pairs on `companies_dq_test`.
- **Top 10 per Country (`sql/q08_top10_per_country.sql`, `5.21s`):** Verified 40 rows (`canada`, `india`, `united kingdom`, `united states`).

---

## Block 4: PySpark Medallion Pipeline & MySQL Parity

| Stage | Metric | Value | Source |
| --- | --- | --- | --- |
| Bronze (`spark/bronze.py`) | Rows written (Parquet) | `1,000,000` in `12.84s` | `bronze_companies` (`multiLine=true`) |
| Silver (`spark/silver.py`) | Clean unique prospects | `768,458` in `31.20s` | `silver_companies` |
| Silver (`spark/silver.py`) | Quarantined rows | `230,563` (`230,054` null + `509` invalid domain) | `silver_quarantine` |
| Silver (`spark/silver.py`) | Duplicate rate | `0.1272%` (`979` removed) → `0.00%` | `silver_metrics.csv` |
| Silver (`spark/silver.py`) | Missing domain rate | `23.01%` → `0.00%` | `silver_metrics.csv` |
| Gold (`spark/gold.py`) | Partitioned Parquet rows | `768,458` in `16.46s` | `gold_prospects` (`std_country`) |
| Gold (`spark/gold.py`) | US partition query benchmark | `245,947` rows in `2.82s` | `WHERE std_country = 'united states'` |
| Parity (`spark/parity_check.py`) | Execution time | `15.40s` | `mysql_spark_parity.csv` |

### Gold Priority Tier Breakdown (`spark/gold.py`)
- `Tier 1 (High, >=75)`: `139,369` prospects (avg score `79.49`)
- `Tier 2 (Medium, 50–74.99)`: `491,146` prospects (avg score `61.63`)
- `Tier 3 (Low, <50)`: `137,943` prospects (avg score `41.20`)

### MySQL vs. Spark SQL Parity (`spark/parity_check.py`)

| Check | MySQL Count | Spark Count | Delta | Cause |
| --- | ---: | ---: | ---: | --- |
| Total Raw Rows | 1,000,000 | 1,000,000 | 0 | Exact match (`multiLine=true`) |
| `R02` Missing Domain | 230,054 | 230,054 | 0 | Exact match |
| `R03` Missing Industry | 40,325 | 40,325 | 0 | Exact match |
| `R04` Missing Country | 327,326 | 327,326 | 0 | Exact match |
| `R05` Missing Founded Year | 503,371 | 503,371 | 0 | Exact match |
| `R06` Invalid Domain Format | 509 | 509 | 0 | Exact match (`REGEXP` vs `RLIKE` with `\\.`) |
| `R08` Impossible Employee Count | 203,247 | 203,247 | 0 | Exact match |
| `R09` Impossible Founded Year | 1 | 1 | 0 | Exact match (`1789`) |
| `R11` Duplicate Domain | 980 | 979 | -1 | MySQL `utf8mb4_unicode_ci` treats `laramée.be` = `laramee.be`; Spark binary grouping keeps them distinct |
