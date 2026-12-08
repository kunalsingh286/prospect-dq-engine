"""Execute all registered DQ rules on raw_companies and companies_dq_test, and export scorecards."""

import time
import pandas as pd

from db import get_connection, get_engine, get_project_root

CREATE_FLAGGED_SQL = """
CREATE TABLE IF NOT EXISTS dq_flagged_rows (
    run_tag VARCHAR(64) NOT NULL,
    rule_id VARCHAR(32) NOT NULL,
    company_id BIGINT NOT NULL,
    PRIMARY KEY (run_tag, rule_id, company_id),
    INDEX idx_flagged_company (run_tag, company_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""


def run_suite(conn, run_tag: str, target_table: str) -> pd.DataFrame:
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS cnt FROM `{target_table}`;")
        total_rows = int(cur.fetchone()["cnt"])

        cur.execute("DELETE FROM dq_results WHERE run_tag = %s;", (run_tag,))
        cur.execute("DELETE FROM dq_flagged_rows WHERE run_tag = %s;", (run_tag,))
        cur.execute("SELECT * FROM dq_rules ORDER BY rule_id;")
        rules = cur.fetchall()

        results = []
        for rule in rules:
            rid = rule["rule_id"]
            rule_sql = rule["sql_query"].replace("{table}", target_table)
            t0 = time.perf_counter()

            q_tag = conn.escape(run_tag)
            q_rid = conn.escape(rid)
            cur.execute(
                f"INSERT IGNORE INTO dq_flagged_rows (run_tag, rule_id, company_id) "
                f"SELECT {q_tag}, {q_rid}, sub.company_id FROM ({rule_sql}) AS sub;"
            )
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM dq_flagged_rows WHERE run_tag = %s AND rule_id = %s;",
                (run_tag, rid),
            )
            failing = int(cur.fetchone()["cnt"])

            cur.execute(
                "SELECT company_id FROM dq_flagged_rows WHERE run_tag = %s AND rule_id = %s ORDER BY company_id LIMIT 5;",
                (run_tag, rid),
            )
            samples = ",".join(str(r["company_id"]) for r in cur.fetchall())
            dt = round(time.perf_counter() - t0, 3)
            fail_pct = round((failing / total_rows) * 100.0, 2) if total_rows else 0.0

            cur.execute(
                """
                INSERT INTO dq_results (
                    run_tag, target_table, rule_id, total_rows,
                    failing_rows, fail_pct, sample_company_ids, exec_seconds
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (run_tag, target_table, rid, total_rows, failing, fail_pct, samples, dt),
            )
            results.append({
                "rule_id": rid,
                "rule_name": rule["rule_name"],
                "dimension": rule["dimension"],
                "severity": rule["severity"],
                "total_rows": total_rows,
                "failing_rows": failing,
                "fail_pct": fail_pct,
                "sample_company_ids": samples,
                "exec_seconds": dt,
            })
        conn.commit()
    return pd.DataFrame(results)


def main() -> None:
    root = get_project_root()
    out_dir = root / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    conn = get_connection(autocommit=False)
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_FLAGGED_SQL)
        conn.commit()

        raw_df = run_suite(conn, "raw_1m", "raw_companies")
        test_df = run_suite(conn, "dq_test_100k", "companies_dq_test")

        raw_df.to_csv(out_dir / "dq_scorecard_raw.csv", index=False)
        test_df.to_csv(out_dir / "dq_scorecard_test.csv", index=False)

        # Export detection rate and reconciliation summaries for dashboard & reporting
        engine = get_engine()
        det_df = pd.read_sql(
            """
            SELECT
                dl.defect_type,
                COUNT(*) AS injected_count,
                SUM(CASE WHEN f.company_id IS NOT NULL THEN 1 ELSE 0 END) AS detected_count,
                ROUND(SUM(CASE WHEN f.company_id IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS detection_rate_pct
            FROM defect_log dl
            LEFT JOIN dq_rules r
                ON r.target_defect_type = dl.defect_type
            LEFT JOIN dq_flagged_rows f
                ON f.run_tag = 'dq_test_100k'
               AND f.rule_id = r.rule_id
               AND f.company_id = dl.company_id
            GROUP BY dl.defect_type
            ORDER BY detection_rate_pct DESC, dl.defect_type;
            """,
            engine,
        )
        det_df.to_csv(out_dir / "defect_detection.csv", index=False)

        recon_sql = (root / "sql" / "q12_reconciliation_summary.sql").read_text(encoding="utf-8")
        recon_clean = "\n".join(l for l in recon_sql.splitlines() if not l.strip().startswith("--")).rstrip().rstrip(";")
        recon_df = pd.read_sql(recon_clean, engine)
        recon_df.to_csv(out_dir / "reconciliation_summary.csv", index=False)

        print(f"DQ Suite complete in {time.perf_counter() - t0:.2f}s")
        print("\n--- raw_companies (1M) Scorecard ---")
        print(raw_df[["rule_id", "rule_name", "dimension", "severity", "failing_rows", "fail_pct", "exec_seconds"]].to_string(index=False))
        print("\n--- Defect Detection Rate (dq_test_100k) ---")
        print(det_df.to_string(index=False))
        tot_inj = int(det_df["injected_count"].sum())
        tot_det = int(det_df["detected_count"].sum())
        print(f"\nOverall Detection: {tot_det:,} / {tot_inj:,} ({tot_det * 100.0 / tot_inj:.2f}%)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
