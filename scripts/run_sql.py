"""Execute one or more .sql files against MySQL prospect_dq and print timed results."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from db import get_connection  # noqa: E402


def run_file(sql_path: Path) -> None:
    sql_text = sql_path.read_text(encoding="utf-8")
    lines = [line for line in sql_text.splitlines() if not line.strip().startswith("--")]
    cleaned = "\n".join(lines)
    statements = [s.strip() for s in cleaned.split(";") if s.strip()]
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            for idx, stmt in enumerate(statements, 1):
                t0 = time.perf_counter()
                cur.execute(stmt)
                rows = cur.fetchall()
                dt = time.perf_counter() - t0
                print(f"\n=== {sql_path.name} [stmt {idx}] ({dt:.2f}s, {len(rows)} rows) ===")
                for r in rows:
                    print(r)
    finally:
        conn.close()


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/run_sql.py <file1.sql> [file2.sql ...]")
        sys.exit(1)
    for arg in sys.argv[1:]:
        run_file(Path(arg))


if __name__ == "__main__":
    main()
