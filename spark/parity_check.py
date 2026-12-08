"""Compare key DQ rule counts between MySQL raw_companies and Spark SQL bronze_companies."""

import sys
import time
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from db import get_engine  # noqa: E402
from spark_utils import get_project_root, get_spark  # noqa: E402

DOMAIN_REGEX = r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*\\.[a-z]{2,15}$"

SPARK_CHECKS = [
    ("TOTAL", "Total Raw Rows", "SELECT COUNT(*) AS cnt FROM bronze_companies"),
    ("R02", "Missing Domain", "SELECT COUNT(*) AS cnt FROM bronze_companies WHERE domain IS NULL OR TRIM(domain) = ''"),
    ("R03", "Missing Industry", "SELECT COUNT(*) AS cnt FROM bronze_companies WHERE industry IS NULL OR TRIM(industry) = ''"),
    ("R04", "Missing Country", "SELECT COUNT(*) AS cnt FROM bronze_companies WHERE country IS NULL OR TRIM(country) = ''"),
    ("R05", "Missing Founded Year", "SELECT COUNT(*) AS cnt FROM bronze_companies WHERE founded_year IS NULL"),
    (
        "R06",
        "Invalid Domain Format",
        f"SELECT COUNT(*) AS cnt FROM bronze_companies WHERE domain IS NOT NULL AND TRIM(domain) <> '' AND LOWER(TRIM(domain)) NOT RLIKE '{DOMAIN_REGEX}'",
    ),
    ("R08", "Impossible Employee Count", "SELECT COUNT(*) AS cnt FROM bronze_companies WHERE employees IS NOT NULL AND (employees <= 0 OR employees > 5000000)"),
    ("R09", "Impossible Founded Year", "SELECT COUNT(*) AS cnt FROM bronze_companies WHERE founded_year IS NOT NULL AND (founded_year < 1800 OR founded_year > 2026)"),
    (
        "R11",
        "Duplicate Domain (All)",
        "SELECT COUNT(*) AS cnt FROM (SELECT ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(domain)) ORDER BY employees DESC, company_id ASC) AS rn FROM bronze_companies WHERE domain IS NOT NULL) t WHERE rn > 1",
    ),
]


def main() -> None:
    root = get_project_root()
    bronze_path = root / "data" / "processed" / "bronze_companies"
    out_csv = root / "data" / "processed" / "mysql_spark_parity.csv"

    engine = get_engine()
    mysql_df = pd.read_sql(
        "SELECT rule_id, failing_rows FROM dq_results WHERE run_tag = 'raw_1m';",
        engine,
    )
    mysql_map = dict(zip(mysql_df["rule_id"], mysql_df["failing_rows"]))
    total_mysql = pd.read_sql("SELECT COUNT(*) AS cnt FROM raw_companies;", engine).iloc[0]["cnt"]
    mysql_map["TOTAL"] = int(total_mysql)

    t0 = time.perf_counter()
    spark = get_spark("prospect-dq-parity")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        spark.read.parquet(str(bronze_path)).createOrReplaceTempView("bronze_companies")
        rows = []
        for rule_id, name, sql in SPARK_CHECKS:
            spark_cnt = int(spark.sql(sql).first()["cnt"])
            mysql_cnt = int(mysql_map[rule_id])
            rows.append({
                "rule_id": rule_id,
                "check_name": name,
                "mysql_count": mysql_cnt,
                "spark_count": spark_cnt,
                "delta": spark_cnt - mysql_cnt,
            })
        df = pd.DataFrame(rows)
        df.to_csv(out_csv, index=False)
        print(f"Parity check complete in {time.perf_counter() - t0:.2f}s")
        print(df.to_string(index=False))
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
