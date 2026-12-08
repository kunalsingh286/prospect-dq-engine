# Product Note: Commercial Prospecting Data Product & DQ Engine

---

## 1. Problem Statement
Commercial sales and marketing teams rely on third-party firmographic feeds and internal CRM records to prioritize B2B outreach. Without automated quality gates and cross-source reconciliation, reps waste capacity on missing/invalid domains (`23.06%` combined in our `1,000,000`-row sample), unstandardized geographies (`32.73%` missing country), impossible headcounts (`20.32%` zero-employee anomalies), and duplicate records (`980` raw duplicate domain rows).

## 2. Target Users & Needs

| Persona | Primary Need | Pain Point Solved |
| --- | --- | --- |
| **Commercial Sales Reps** | Deduplicated, scored prospect list (`gold_prospects`) with valid domains and accurate employee sizing | Eliminates duplicate outreach collisions and surfaces `139,369` Tier-1 accounts (`avg score 79.49`) first |
| **Analytics & Ops Team** | Measurable DQ scorecard, ground-truth rule recall, and parity between MySQL ops store and Spark analytical warehouse | Replaces ad-hoc SQL checks with a `16`-rule scorecard (`dq_rules`) and automated CRM reconciliation |

## 3. Product Requirements Summary
1. **Quality Gate (`MySQL`):** `16` named SQL rules across Completeness, Validity, Uniqueness, Consistency, and Timeliness (`dq_rules` / `dq_results`).
2. **Rule Verification (`Ground Truth`):** `100,000`-row defect benchmark (`companies_dq_test` + `defect_log`) achieving `100.00%` (`23,000 / 23,000`) recall across 8 defect types.
3. **Cross-System Reconciliation:** Master vs. `200,000`-row CRM comparison classifying every mismatch (`589,908` missing in CRM, `20,000` missing in master, `35,026` attribute conflicts, `145,014` clean matches).
4. **Medallion Pipeline & Scoring (`PySpark`):** Bronze (`1,000,000` rows) → Silver (`768,458` clean unique prospects + `230,563` quarantined) → Gold (`768,458` scored prospects, Parquet partitioned by `std_country`).
5. **Observability Dashboard (`Streamlit`):** Self-serve DQ scorecard, defect recall, parity table, and top-scored prospects explorer.

## 4. Prospect Priority Score (`0–100`, Gold Layer)
Transparent, deterministic rules (zero black-box ML):
- **Size Band (`35 pts`):** `Enterprise (501+)` = 35, `Mid-Market (51–500)` = 30, `Small (11–50)` = 22, `Micro (1–10)` = 12, `Unknown` = 5.
- **Industry Fit (`25 pts`):** Target B2B commercial verticals = 25, other known industry = 15, missing = 0.
- **Data Completeness (`25 pts`):** `completeness_score * 25` across 6 core fields.
- **Company Age (`15 pts`):** `>= 10 yrs` = 15, `3–9 yrs` = 10, `< 3 yrs` = 6, unknown = 3.

## 5. Prioritized Enhancement Backlog

| Priority | Enhancement | Rationale / Business Value | Target Metric |
| --- | --- | --- | --- |
| **P0 (Shipped)** | 16-rule DQ suite + domain normalization + survivorship dedupe | Eliminates invalid/duplicate prospects before Gold | Duplicate rate `0.1272% -> 0.00%`; Missing domain `23.01% -> 0.00%` |
| **P0 (Shipped)** | Master vs. CRM reconciliation + Top-5 RCA notes | Surfaces `35,026` conflicting records & `20,000` orphan CRM accounts | `100%` mismatches classified |
| **P1 (Shipped)** | PySpark Bronze/Silver/Gold + MySQL-Spark parity check | Guarantees analytical lake matches MySQL rules | `8/9` exact (`0` delta); `1` collation delta explained |
| **P1 (Shipped)** | Streamlit DQ Scorecard + `run_all.sh` | 1-command visibility & reproducibility | End-to-end timed pipeline |
| **P2 (Next)** | Fallback `size_range` midpoint imputation when `employees = 0` | Recovers `203,247` zero-employee records for sizing | Reduce `Unknown` size band in Gold |
| **P2 (Next)** | Punycode IDN normalization + HTTP/MX domain liveness check | Fixes internationalized domains flagged by ASCII regex (`R06`) | Reduce false-positive IDN quarantine |

## 6. Success Metrics (Measured Baseline vs. Silver/Gold)

| Metric | Raw / Baseline | Post-Cleaning (Silver/Gold) | Source |
| --- | --- | --- | --- |
| Total records processed | `1,000,000` | `768,458` clean (`230,563` quarantined) | `results.md` |
| Duplicate domain rate | `0.1272%` (`979` Spark / `980` MySQL) | `0.00%` (`0` duplicates in Silver) | `silver_metrics.csv` |
| Missing domain rate | `23.01%` (`230,054` rows) | `0.00%` (`0` nulls in Silver/Gold) | `silver_metrics.csv` |
| Defect detection rate (100k test) | — | `100.00%` (`23,000 / 23,000`) | `q15_detection_rate.sql` |
| Gold US partition query time | — | `2.82s` (`245,947` US rows) | `spark/gold.py` |
