# Prospect Data Quality Engine: Project Explained

**Date:** Dec 7, 2026 · **Author:** Kunal Singh

---

## 1. The Real-World Problem

Amex's commercial business sells cards and expense tools to companies, and its sales team needs a trustworthy list of prospects: companies worth calling, with correct website, industry, size and country.

That list is a **data product**, and the team in the job description owns it. Their daily work is:
- Checking that the data is correct, with no duplicates and no missing or wrong values
- Finding the cause when something looks wrong
- Comparing the list against other systems to see where they disagree
- Improving the product based on what sales and analytics teams need

The tools for this are SQL (MySQL, Hive) and Spark.

---

## 2. What We Are Building

We build a realistic commercial prospecting data quality engine on public company data. You act as the analyst who owns a prospect list and has to prove it is trustworthy. There are four parts:

### Part 1: A Messy Company List in MySQL
We load 1 million companies from a public file into MySQL. Rows look like this:

| name | domain | country | employees |
| --- | --- | --- | --- |
| Acme Inc | acme.com | US | 50 |
| ACME Incorporated | acme.com | United States | 50 |
| Beta LLC | *(empty)* | USA | -5 |

Even in these three rows: the first two are likely the same company (a duplicate), the country is written two ways, Beta has no website, and `-5` employees is impossible.

### Part 2: Data-Quality Rules in SQL
At least 15 named queries, each checking one thing: missing values, invalid website formats, duplicates, inconsistent country names, impossible numbers. Each rule reports how many rows fail. This proves **validation and quality assessment**.

### Part 3: Testing the Rules with Planted Defects
To prove the rules work, we copy 100k rows and deliberately break some of them (e.g., blanking domains, adding duplicates, corrupting formats), logging every planted defect in `defect_log`. Then we run the rules and compute the **measured detection rate** (`detected / injected`) per defect type and overall.

### Part 4: Reconciliation Against a Second Source
Companies keep prospects in a CRM that often disagrees with the master list. We generate a synthetic CRM extract (~200k accounts) with planned mismatches and compare them with SQL joins:
- **Missing in CRM:** In master but missing in CRM
- **Missing in Master:** In CRM but missing in master
- **Attribute Conflict:** In both, but with conflicting values (e.g., different industry or size)

Every difference gets a cause, and you write a short root-cause note for the top issues.

---

## 3. The Spark Layer (Hive-Style ETL)

Because the role uses Hive and Spark, the same data runs through PySpark in three medallion stages:
1. **Bronze:** Raw data ingested with an explicit schema.
2. **Silver:** Cleaned data with standardized country, industry, and domain, deduplicated using a documented survivorship rule.
3. **Gold:** Final prospect table with a rules-based priority score (size band, industry fit, completeness, company age) partitioned by country in Parquet.

We re-run the key DQ checks in Spark SQL and confirm the counts agree with MySQL — and explain any discrepancy (e.g., regex engine or null-handling differences).

---

## 4. The Product Layer

A one-page product note defines who uses this data (commercial sales & analytics), their core requirements, a prioritized enhancement backlog, and measurable success metrics (e.g., duplicate rate before vs after, missing-domain reduction). This demonstrates translating business needs into data product enhancements.

---

## 5. What You Can Say in the Interview

> *"I built a pipeline that loads 1M company records into MySQL, ran a suite of SQL data-quality rules, validated them by planting known defects and measuring detection rates, reconciled the master list against a CRM extract by root cause, and cross-checked the bronze/silver/gold pipeline in Spark SQL."*

Every clause maps directly to the job description — backed by real, reproducible metrics from `results.md`.
