"""Shared SparkSession factory configured for WSL 10GB memory cap."""

from pathlib import Path
from pyspark.sql import SparkSession


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def get_spark(app_name: str) -> SparkSession:
    return (
        SparkSession.builder.appName(app_name)
        .master("local[4]")
        .config("spark.driver.memory", "4g")
        .config("spark.sql.shuffle.partitions", "16")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
