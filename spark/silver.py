"""Silver layer: standardize country/industry/domain, quarantine invalid domains, and deduplicate."""

import time
import pandas as pd

from spark_utils import get_project_root, get_spark

DOMAIN_REGEX = r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*\\.[a-z]{2,15}$"


def main() -> None:
    root = get_project_root()
    bronze_path = root / "data" / "processed" / "bronze_companies"
    silver_out = root / "data" / "processed" / "silver_companies"
    quarantine_out = root / "data" / "processed" / "silver_quarantine"
    metrics_csv = root / "data" / "processed" / "silver_metrics.csv"

    t0 = time.perf_counter()
    spark = get_spark("prospect-dq-silver")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        spark.read.parquet(str(bronze_path)).createOrReplaceTempView("bronze_companies")

        standardized = spark.sql(f"""
            WITH cleaned AS (
                SELECT
                    company_id,
                    source_id,
                    TRIM(name) AS company_name,
                    NULLIF(
                        REGEXP_REPLACE(
                            REGEXP_REPLACE(LOWER(TRIM(domain)), '^https?://(www\\.)?', ''),
                            '/.*$', ''
                        ),
                        ''
                    ) AS norm_domain,
                    CASE
                        WHEN founded_year BETWEEN 1800 AND 2026 THEN founded_year
                        ELSE NULL
                    END AS founded_year_clean,
                    NULLIF(LOWER(TRIM(industry)), '') AS std_industry,
                    size_range,
                    NULLIF(LOWER(TRIM(locality)), '') AS locality,
                    CASE
                        WHEN country IS NULL OR TRIM(country) = '' THEN NULL
                        WHEN LOWER(TRIM(country)) IN ('us', 'usa', 'u.s.', 'u.s.a.', 'united states') THEN 'united states'
                        WHEN LOWER(TRIM(country)) IN ('uk', 'u.k.', 'great britain', 'united kingdom') THEN 'united kingdom'
                        ELSE LOWER(TRIM(country))
                    END AS std_country,
                    linkedin_url,
                    CASE
                        WHEN employees IS NOT NULL AND employees > 0 AND employees <= 5000000 THEN employees
                        ELSE NULL
                    END AS employees_clean,
                    total_employees
                FROM bronze_companies
            ),
            scored AS (
                SELECT
                    *,
                    (norm_domain IS NOT NULL AND norm_domain RLIKE '{DOMAIN_REGEX}') AS is_valid_domain,
                    ROUND(
                        (
                            (CASE WHEN norm_domain IS NOT NULL THEN 1 ELSE 0 END) +
                            (CASE WHEN company_name IS NOT NULL AND company_name <> '' THEN 1 ELSE 0 END) +
                            (CASE WHEN std_industry IS NOT NULL THEN 1 ELSE 0 END) +
                            (CASE WHEN std_country IS NOT NULL THEN 1 ELSE 0 END) +
                            (CASE WHEN employees_clean IS NOT NULL THEN 1 ELSE 0 END) +
                            (CASE WHEN founded_year_clean IS NOT NULL THEN 1 ELSE 0 END)
                        ) / 6.0,
                        4
                    ) AS completeness_score
                FROM cleaned
            )
            SELECT * FROM scored
        """)
        standardized.cache()
        standardized.createOrReplaceTempView("standardized")

        raw_total = standardized.count()
        raw_missing_domain = spark.sql("SELECT COUNT(*) c FROM standardized WHERE norm_domain IS NULL").first()["c"]
        raw_invalid_domain = spark.sql("SELECT COUNT(*) c FROM standardized WHERE norm_domain IS NOT NULL AND NOT is_valid_domain").first()["c"]

        # Quarantine rows without valid domain
        quarantine_df = spark.sql("SELECT * FROM standardized WHERE NOT is_valid_domain")
        quarantine_df.write.mode("overwrite").parquet(str(quarantine_out))
        quarantine_cnt = spark.read.parquet(str(quarantine_out)).count()

        # Deduplicate valid-domain rows using survivorship rule
        valid_cnt = spark.sql("SELECT COUNT(*) c FROM standardized WHERE is_valid_domain").first()["c"]
        silver_df = spark.sql("""
            WITH ranked AS (
                SELECT
                    *,
                    ROW_NUMBER() OVER (
                        PARTITION BY norm_domain
                        ORDER BY employees_clean DESC NULLS LAST, completeness_score DESC, company_id ASC
                    ) AS rn
                FROM standardized
                WHERE is_valid_domain
            )
            SELECT
                company_id, source_id, company_name, norm_domain, founded_year_clean,
                std_industry, size_range, locality, std_country, linkedin_url,
                employees_clean, total_employees, is_valid_domain, completeness_score
            FROM ranked
            WHERE rn = 1
        """)
        silver_df.write.mode("overwrite").parquet(str(silver_out))

        silver_read = spark.read.parquet(str(silver_out))
        silver_read.createOrReplaceTempView("silver_companies")
        silver_cnt = silver_read.count()
        silver_dupes = valid_cnt - silver_cnt
        silver_null_dom = spark.sql("SELECT COUNT(*) c FROM silver_companies WHERE norm_domain IS NULL").first()["c"]
        silver_dup_check = spark.sql(
            "SELECT COUNT(*) c FROM (SELECT norm_domain FROM silver_companies GROUP BY norm_domain HAVING COUNT(*) > 1)"
        ).first()["c"]

        elapsed = time.perf_counter() - t0
        dup_before_pct = round(silver_dupes * 100.0 / valid_cnt, 4) if valid_cnt else 0.0
        miss_before_pct = round(raw_missing_domain * 100.0 / raw_total, 2) if raw_total else 0.0

        metrics = pd.DataFrame([{
            "raw_total": raw_total,
            "raw_missing_domain": raw_missing_domain,
            "raw_missing_domain_pct": miss_before_pct,
            "raw_invalid_domain": raw_invalid_domain,
            "valid_domain_rows": valid_cnt,
            "duplicates_removed": silver_dupes,
            "duplicate_rate_before_pct": dup_before_pct,
            "duplicate_rate_after_pct": 0.0 if silver_dup_check == 0 else -1.0,
            "silver_rows": silver_cnt,
            "silver_missing_domain": silver_null_dom,
            "quarantine_rows": quarantine_cnt,
            "elapsed_seconds": round(elapsed, 2),
        }])
        metrics.to_csv(metrics_csv, index=False)
        print(f"Silver Parquet written: {silver_cnt:,} rows (quarantined: {quarantine_cnt:,}, deduped: {silver_dupes:,}) in {elapsed:.2f}s")
        print(metrics.to_string(index=False))
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
