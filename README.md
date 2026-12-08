# Commercial Prospecting Data Quality & Reconciliation Engine

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://prospect-dq-engine.streamlit.app/) **Live Dashboard:** https://prospect-dq-engine.streamlit.app/

End-to-end **MySQL + PySpark (Hive-style Spark SQL)** data quality, ground-truth defect testing, cross-source CRM reconciliation, and prospect scoring data product built on a `1,000,000`-row sample of the People Data Labs `7.17M` company dataset.

---

## Architecture

```text
  People Data Labs CSV (7,173,426 rows)
         │  deterministic sample (seed=42): 1,000,000 rows
         ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │ Module A: MySQL 8.0 Operational Store & DQ Engine                    │
  │  • raw_companies (1M rows, indexed on domain & country)              │
  │  • column_profile (11 columns profiled)                              │
  │  • dq_rules (16 rules, 5 dimensions) + dq_results + dq_flagged_rows  │
  │  • companies_dq_test (100k rows) + defect_log (23,000 planted bugs)  │
  │  • crm_accounts (200k synthetic accounts) -> SQL reconciliation      │
  └──────────────────────────────────────────────────────────────────────┘
         │  same 1,000,000-row sample CSV
         ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │ Module B: PySpark Medallion Pipeline (Spark SQL)                     │
  │  • Bronze (1,000,000 rows, explicit schema + multiLine=true)         │
  │  • Silver (768,458 clean unique prospects + 230,563 quarantined)     │
  │  • Gold (768,458 scored prospects, Parquet partitioned by country)   │
  │  • Parity Audit: MySQL vs Spark SQL rule count comparison            │
  └──────────────────────────────────────────────────────────────────────┘
         │
         ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │ Product Layer: Product Note, Data Dictionary, RCA & Streamlit UI     │
  └──────────────────────────────────────────────────────────────────────┘
```

---

## Measured Results (From Actual Runs — See [results.md](results.md))

| Metric | Measured Result |
| --- | --- |
| Raw rows sampled & loaded into MySQL (`raw_companies`) | **1,000,000** (`94.16s` total load + index) |
| SQL Data Quality rules implemented (`dq_rules`) | **16 rules** across Completeness, Validity, Uniqueness, Consistency, Timeliness |
| Planted defect detection rate (`companies_dq_test`, 100k rows) | **100.00%** (`23,000 / 23,000` across 8 defect types) |
| Silver deduplication & missing-domain reduction | Duplicate rate **0.1272% → 0.00%** (`979` removed); Missing domain **23.01% → 0.00%** (`230,563` quarantined) |
| Master vs. CRM reconciliation (`crm_accounts`, 200k rows) | `589,908` missing in CRM · `20,000` missing in master · `35,026` attribute conflicts · `145,014` clean matches |
| MySQL vs. Spark SQL parity (`spark/parity_check.py`) | **8 / 9 exact (`0` delta)**; `R11` (`-1`) traced to MySQL `utf8mb4_unicode_ci` accent folding (`laramée.be` = `laramee.be`) |
| Gold layer (`gold_prospects`, Parquet partitioned by `std_country`) | **768,458** prospects (`139,369` Tier 1, `491,146` Tier 2, `137,943` Tier 3); US partition query (`245,947` rows) in **2.82s** |

---

## Dashboard Showcase

![KPI Overview](docs/screenshots/01_kpi_overview.png)

<details>
<summary>View All Dashboard Tabs (DQ Scorecard, Defect Recall & Reconciliation, MySQL vs Spark Parity, Gold Prospects)</summary>

### 1. 16-Rule DQ Scorecard (`raw_companies`, 1M rows)
![DQ Scorecard](docs/screenshots/02_dq_scorecard.jpg)

### 2. Ground-Truth Defect Recall & CRM Reconciliation
![Defect Recall and Reconciliation](docs/screenshots/03_defect_recall_reconciliation.png)

### 3. MySQL vs. Spark SQL Parity & Silver Deduplication
![MySQL vs Spark Parity](docs/screenshots/04_mysql_spark_parity.png)
![Silver Deduplication Summary](docs/screenshots/05_silver_dedupe_summary.png)

### 4. Top-Scored Gold Prospects & Raw Column Profile
![Top Gold Prospects](docs/screenshots/06_top_gold_prospects.jpg)
![Raw Column Profile](docs/screenshots/07_raw_column_profile.png)

</details>

---

## Repository Structure

```text
├── src/
│   ├── db.py               # .env loader, PyMySQL & SQLAlchemy connections
│   ├── load_mysql.py       # Fixed-seed 1M sampler + typed MySQL loader + indexes
│   ├── profile_data.py     # Automated column profiler (null %, distinct, top-5)
│   ├── inject_defects.py   # 100k test copy + 23k planted defects across 8 types
│   ├── generate_crm.py     # 200k synthetic CRM extract with planned mismatches
│   ├── setup_dq_rules.py   # Registers 16 DQ rules & 148 canonical industries
│   └── run_dq.py           # Runs DQ suite on raw_1m & dq_test_100k, exports CSVs
├── sql/                    # 15 core SQL queries (nulls, dedupe, REGEXP, recon, CTEs, recall)
├── spark/
│   ├── spark_utils.py      # Shared local[4], 4g-driver SparkSession builder
│   ├── bronze.py           # Explicit schema CSV -> Bronze Parquet (1M rows)
│   ├── silver.py           # Spark SQL standardization, quarantine & survivorship dedupe
│   ├── gold.py             # Weighted priority scoring -> country-partitioned Parquet
│   └── parity_check.py     # Cross-engine MySQL vs Spark SQL verification
├── dashboard/app.py        # Streamlit DQ Scorecard & Top Gold Prospects explorer
├── docs/
│   ├── product_note.md     # 1-page PM note: personas, scoring design, P0/P1/P2 backlog
│   ├── data_dictionary.md  # Full Bronze/Silver/Gold/MySQL schema & business rules
│   └── root_cause_notes.md # Top-5 RCA notes + MySQL/Spark parity analysis
├── scripts/                # Setup checker, SQL runner & WSL sync utilities
├── results.md              # Verified outputs & timings from actual runs
└── run_all.sh              # One-command timed pipeline runner
```

---

## Quickstart (Reproduce Everything)

1. **Configure `.env` (in project root):**
   ```env
   MYSQL_HOST=127.0.0.1
   MYSQL_PORT=3306
   MYSQL_USER=prospect_user
   MYSQL_PASSWORD=your_password
   MYSQL_DB=prospect_dq
   ```
2. **Place dataset:** Download `peopledatalabssf/free-7-million-company-dataset` into `data/raw/companies_full.csv`.
3. **Run full pipeline:**
   ```bash
   chmod +x run_all.sh
   ./run_all.sh
   ```
4. **Launch Streamlit Scorecard locally:**
   ```bash
   streamlit run dashboard/app.py
   ```
5. **Deploy to Streamlit Community Cloud:** Point a new app at `kunalsingh286/prospect-dq-engine`, branch `main`, main file `dashboard/app.py` (reads lightweight aggregated outputs from `dashboard/data/`).
