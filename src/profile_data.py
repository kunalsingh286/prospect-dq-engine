"""Profile every column of raw_companies and persist results to MySQL and CSV."""

import json
import time
import pandas as pd

from db import get_connection, get_project_root

COLUMNS = [
    ("source_id", "numeric"),
    ("name", "text"),
    ("domain", "text"),
    ("founded_year", "numeric"),
    ("industry", "text"),
    ("size_range", "text"),
    ("locality", "text"),
    ("country", "text"),
    ("linkedin_url", "text"),
    ("employees", "numeric"),
    ("total_employees", "numeric"),
]

CREATE_PROFILE_SQL = """
CREATE TABLE column_profile (
    column_name VARCHAR(64) NOT NULL PRIMARY KEY,
    data_kind VARCHAR(16) NOT NULL,
    total_rows BIGINT NOT NULL,
    null_count BIGINT NOT NULL,
    null_pct DECIMAL(6, 2) NOT NULL,
    distinct_count BIGINT NOT NULL,
    top_values_json TEXT NULL,
    numeric_stats_json TEXT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""


def main() -> None:
    root = get_project_root()
    out_csv = root / "data" / "processed" / "column_profile.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    conn = get_connection(autocommit=False)
    profile_rows = []

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM raw_companies;")
            total_rows = int(cur.fetchone()["cnt"])

            for col, kind in COLUMNS:
                cur.execute(
                    f"SELECT COUNT(*) - COUNT(`{col}`) AS null_cnt, "
                    f"COUNT(DISTINCT `{col}`) AS dist_cnt FROM raw_companies;"
                )
                agg = cur.fetchone()
                null_cnt = int(agg["null_cnt"])
                dist_cnt = int(agg["dist_cnt"])
                null_pct = round((null_cnt / total_rows) * 100.0, 2) if total_rows else 0.0

                cur.execute(
                    f"SELECT `{col}` AS val, COUNT(*) AS cnt "
                    f"FROM raw_companies WHERE `{col}` IS NOT NULL "
                    f"GROUP BY `{col}` ORDER BY cnt DESC LIMIT 5;"
                )
                top_vals = [{"value": str(r["val"]), "count": int(r["cnt"])} for r in cur.fetchall()]

                num_stats = None
                if kind == "numeric":
                    cur.execute(
                        f"SELECT MIN(`{col}`) AS min_v, MAX(`{col}`) AS max_v, "
                        f"ROUND(AVG(`{col}`), 2) AS avg_v FROM raw_companies;"
                    )
                    st = cur.fetchone()
                    num_stats = {
                        "min": int(st["min_v"]) if st["min_v"] is not None else None,
                        "max": int(st["max_v"]) if st["max_v"] is not None else None,
                        "avg": float(st["avg_v"]) if st["avg_v"] is not None else None,
                    }

                profile_rows.append({
                    "column_name": col,
                    "data_kind": kind,
                    "total_rows": total_rows,
                    "null_count": null_cnt,
                    "null_pct": null_pct,
                    "distinct_count": dist_cnt,
                    "top_values_json": json.dumps(top_vals),
                    "numeric_stats_json": json.dumps(num_stats) if num_stats else None,
                })

            cur.execute("DROP TABLE IF EXISTS column_profile;")
            cur.execute(CREATE_PROFILE_SQL)
            cur.executemany(
                """
                INSERT INTO column_profile (
                    column_name, data_kind, total_rows, null_count,
                    null_pct, distinct_count, top_values_json, numeric_stats_json
                ) VALUES (%(column_name)s, %(data_kind)s, %(total_rows)s, %(null_count)s,
                          %(null_pct)s, %(distinct_count)s, %(top_values_json)s, %(numeric_stats_json)s)
                """,
                profile_rows,
            )
        conn.commit()
    finally:
        conn.close()

    df = pd.DataFrame(profile_rows)
    df.to_csv(out_csv, index=False)
    elapsed = time.perf_counter() - t0
    print(f"Profiled {len(profile_rows)} columns across {total_rows:,} rows in {elapsed:.2f}s")
    print(df[["column_name", "null_count", "null_pct", "distinct_count"]].to_string(index=False))


if __name__ == "__main__":
    main()
