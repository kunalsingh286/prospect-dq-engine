"""Gold layer: score commercial prospects, partition Parquet by country, and benchmark query."""

import time

from spark_utils import get_project_root, get_spark

TARGET_INDUSTRIES = (
    "'information technology and services', 'computer software', 'financial services', "
    "'marketing and advertising', 'management consulting', 'hospital & health care', "
    "'retail', 'construction'"
)


def main() -> None:
    root = get_project_root()
    silver_path = root / "data" / "processed" / "silver_companies"
    gold_out = root / "data" / "processed" / "gold_prospects"
    top_out = root / "data" / "processed" / "gold_top_prospects.csv"

    t0 = time.perf_counter()
    spark = get_spark("prospect-dq-gold")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        spark.read.parquet(str(silver_path)).createOrReplaceTempView("silver_companies")

        gold_df = spark.sql(f"""
            WITH features AS (
                SELECT
                    company_id,
                    norm_domain,
                    company_name,
                    COALESCE(std_country, 'unknown') AS std_country,
                    COALESCE(std_industry, 'unknown') AS std_industry,
                    employees_clean,
                    CASE
                        WHEN employees_clean >= 501 THEN 'Enterprise (501+)'
                        WHEN employees_clean >= 51 THEN 'Mid-Market (51-500)'
                        WHEN employees_clean >= 11 THEN 'Small (11-50)'
                        WHEN employees_clean >= 1 THEN 'Micro (1-10)'
                        ELSE 'Unknown'
                    END AS size_band,
                    CASE
                        WHEN founded_year_clean IS NOT NULL THEN (2026 - founded_year_clean)
                        ELSE NULL
                    END AS company_age,
                    completeness_score,
                    CASE
                        WHEN employees_clean >= 501 THEN 35.0
                        WHEN employees_clean >= 51 THEN 30.0
                        WHEN employees_clean >= 11 THEN 22.0
                        WHEN employees_clean >= 1 THEN 12.0
                        ELSE 5.0
                    END AS score_size,
                    CASE
                        WHEN std_industry IN ({TARGET_INDUSTRIES}) THEN 25.0
                        WHEN std_industry IS NOT NULL THEN 15.0
                        ELSE 0.0
                    END AS score_industry,
                    ROUND(completeness_score * 25.0, 2) AS score_completeness,
                    CASE
                        WHEN founded_year_clean IS NOT NULL AND (2026 - founded_year_clean) >= 10 THEN 15.0
                        WHEN founded_year_clean IS NOT NULL AND (2026 - founded_year_clean) >= 3 THEN 10.0
                        WHEN founded_year_clean IS NOT NULL THEN 6.0
                        ELSE 3.0
                    END AS score_age
                FROM silver_companies
            )
            SELECT
                company_id,
                norm_domain,
                company_name,
                std_country,
                std_industry,
                employees_clean,
                size_band,
                company_age,
                completeness_score,
                ROUND(score_size + score_industry + score_completeness + score_age, 2) AS prospect_priority_score,
                CASE
                    WHEN (score_size + score_industry + score_completeness + score_age) >= 75 THEN 'Tier 1 (High)'
                    WHEN (score_size + score_industry + score_completeness + score_age) >= 50 THEN 'Tier 2 (Medium)'
                    ELSE 'Tier 3 (Low)'
                END AS priority_tier
            FROM features
        """)

        gold_df.write.mode("overwrite").partitionBy("std_country").parquet(str(gold_out))
        build_secs = time.perf_counter() - t0

        # Benchmark partitioned Parquet read & Top 10 per country query (Q8 in Spark SQL)
        t_q = time.perf_counter()
        gold_read = spark.read.parquet(str(gold_out))
        gold_read.createOrReplaceTempView("gold_prospects")
        total_gold = gold_read.count()

        us_cnt = spark.sql("SELECT COUNT(*) c FROM gold_prospects WHERE std_country = 'united states'").first()["c"]
        query_secs = time.perf_counter() - t_q

        top_df = spark.sql("""
            WITH ranked AS (
                SELECT
                    std_country,
                    company_id,
                    company_name,
                    norm_domain,
                    std_industry,
                    employees_clean,
                    size_band,
                    company_age,
                    completeness_score,
                    prospect_priority_score,
                    priority_tier,
                    DENSE_RANK() OVER (
                        PARTITION BY std_country
                        ORDER BY prospect_priority_score DESC, employees_clean DESC, company_id ASC
                    ) AS country_rank
                FROM gold_prospects
                WHERE std_country IN ('united states', 'united kingdom', 'india', 'canada')
            )
            SELECT * FROM ranked WHERE country_rank <= 10
            ORDER BY std_country, country_rank
        """).toPandas()
        top_df.to_csv(top_out, index=False)

        tiers = spark.sql("""
            SELECT priority_tier, COUNT(*) AS cnt, ROUND(AVG(prospect_priority_score), 2) AS avg_score
            FROM gold_prospects GROUP BY priority_tier ORDER BY priority_tier
        """).toPandas()

        print(f"Gold Parquet written: {total_gold:,} rows in {build_secs:.2f}s | US partition count: {us_cnt:,} | Query benchmark: {query_secs:.2f}s")
        print(tiers.to_string(index=False))
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
