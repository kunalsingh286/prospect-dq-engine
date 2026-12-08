"""Verify WSL environment: Java 17, Python deps, MySQL connection, and table counts."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from db import get_connection  # noqa: E402


def main() -> None:
    java_out = subprocess.run(["java", "-version"], capture_output=True, text=True)
    java_line = (java_out.stderr or java_out.stdout).splitlines()[0]
    print(f"Java: {java_line}")

    import pandas, pymysql, pyspark, pyarrow, streamlit  # noqa: F401
    print(f"Python packages OK (PySpark {pyspark.__version__}, Pandas {pandas.__version__})")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM raw_companies;")
            raw_cnt = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM column_profile;")
            prof_cnt = cur.fetchone()["cnt"]
        print(f"MySQL prospect_dq OK | raw_companies: {raw_cnt:,} rows | column_profile: {prof_cnt} rows")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
