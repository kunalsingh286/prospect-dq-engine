"""Bronze layer: ingest the 1M-row sample CSV into Spark with an explicit schema."""

import time
from pyspark.sql.types import LongType, IntegerType, StringType, StructField, StructType

from spark_utils import get_project_root, get_spark

BRONZE_SCHEMA = StructType([
    StructField("company_id", LongType(), False),
    StructField("source_id", LongType(), True),
    StructField("name", StringType(), True),
    StructField("domain", StringType(), True),
    StructField("founded_year", IntegerType(), True),
    StructField("industry", StringType(), True),
    StructField("size_range", StringType(), True),
    StructField("locality", StringType(), True),
    StructField("country", StringType(), True),
    StructField("linkedin_url", StringType(), True),
    StructField("employees", IntegerType(), True),
    StructField("total_employees", IntegerType(), True),
])


def main() -> None:
    root = get_project_root()
    sample_csv = root / "data" / "raw" / "companies_1m_sample.csv"
    bronze_out = root / "data" / "processed" / "bronze_companies"

    t0 = time.perf_counter()
    spark = get_spark("prospect-dq-bronze")
    spark.sparkContext.setLogLevel("ERROR")
    try:
        df = (
            spark.read.option("header", "true")
            .option("multiLine", "true")
            .option("escape", '"')
            .schema(BRONZE_SCHEMA)
            .csv(str(sample_csv))
        )
        df.write.mode("overwrite").parquet(str(bronze_out))
        cnt = spark.read.parquet(str(bronze_out)).count()
        print(f"Bronze Parquet written: {cnt:,} rows in {time.perf_counter() - t0:.2f}s")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
