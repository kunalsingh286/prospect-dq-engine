"""Sample 1M rows with a fixed seed from raw CSV and load into MySQL raw_companies."""

import csv
import time
from pathlib import Path
import numpy as np
import pandas as pd

from db import get_connection, get_project_root

SEED = 42
SAMPLE_SIZE = 1_000_000
CHUNK_SIZE = 200_000
BATCH_SIZE = 20_000

CREATE_TABLE_SQL = """
CREATE TABLE raw_companies (
    company_id BIGINT NOT NULL PRIMARY KEY,
    source_id BIGINT NULL,
    name VARCHAR(512) NULL,
    domain VARCHAR(255) NULL,
    founded_year INT NULL,
    industry VARCHAR(255) NULL,
    size_range VARCHAR(64) NULL,
    locality VARCHAR(255) NULL,
    country VARCHAR(120) NULL,
    linkedin_url VARCHAR(512) NULL,
    employees INT NULL,
    total_employees INT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""

INSERT_SQL = """
INSERT INTO raw_companies (
    company_id, source_id, name, domain, founded_year, industry,
    size_range, locality, country, linkedin_url, employees, total_employees
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


def _clean_str(val: object, max_len: int) -> str | None:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    s = str(val).strip()
    return s[:max_len] if s else None


def _clean_int(val: object) -> int | None:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return None


def _resolve_raw_csv(root: Path) -> Path:
    candidates = [
        root / "data" / "raw" / "companies_full.csv",
        root / "data" / "raw" / "companies_sorted.csv",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(f"No raw CSV found in {root / 'data' / 'raw'}")


def _count_data_rows(csv_path: Path) -> int:
    """Count logical CSV records (handles multi-line quoted fields accurately)."""
    total = 0
    for chunk in pd.read_csv(csv_path, usecols=[0], chunksize=500_000, dtype=str, keep_default_na=False):
        total += len(chunk)
    return total


def sample_to_csv(raw_csv: Path, sample_csv: Path, sample_size: int, seed: int) -> tuple[int, int]:
    """Deterministically sample rows across the full CSV and write a clean sample CSV."""
    total_rows = _count_data_rows(raw_csv)
    target = min(sample_size, total_rows)
    rng = np.random.default_rng(seed)
    chosen_idx = np.sort(rng.choice(total_rows, size=target, replace=False))

    sample_csv.parent.mkdir(parents=True, exist_ok=True)
    headers = [
        "company_id", "source_id", "name", "domain", "founded_year", "industry",
        "size_range", "locality", "country", "linkedin_url", "employees", "total_employees",
    ]

    company_id = 0
    row_offset = 0
    pos = 0
    n_chosen = len(chosen_idx)

    with open(sample_csv, "w", newline="", encoding="utf-8") as out_f:
        writer = csv.writer(out_f)
        writer.writerow(headers)

        reader = pd.read_csv(raw_csv, chunksize=CHUNK_SIZE, dtype=str, keep_default_na=False)
        for chunk in reader:
            chunk_len = len(chunk)
            end_offset = row_offset + chunk_len
            end_pos = int(np.searchsorted(chosen_idx, end_offset, side="left"))
            if end_pos > pos:
                local_idx = chosen_idx[pos:end_pos] - row_offset
                sub = chunk.iloc[local_idx]
                rows_to_write = []
                for tup in sub.itertuples(index=False, name=None):
                    company_id += 1
                    rows_to_write.append((
                        company_id,
                        _clean_int(tup[0]),
                        _clean_str(tup[1], 512),
                        _clean_str(tup[2], 255),
                        _clean_int(tup[3]),
                        _clean_str(tup[4], 255),
                        _clean_str(tup[5], 64),
                        _clean_str(tup[6], 255),
                        _clean_str(tup[7], 120),
                        _clean_str(tup[8], 512),
                        _clean_int(tup[9]),
                        _clean_int(tup[10]),
                    ))
                writer.writerows(rows_to_write)
                pos = end_pos
            row_offset = end_offset
            if pos >= n_chosen:
                break

    return total_rows, company_id


def load_sample_to_mysql(sample_csv: Path) -> tuple[int, float, float]:
    """Create raw_companies, bulk-insert rows from sample_csv, and build indexes."""
    conn = get_connection(autocommit=False)
    t_load_start = time.perf_counter()
    try:
        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS raw_companies;")
            cur.execute(CREATE_TABLE_SQL)
        conn.commit()

        batch: list[tuple] = []
        inserted = 0
        with open(sample_csv, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader)  # skip header
            with conn.cursor() as cur:
                for row in reader:
                    rec = (
                        int(row[0]),
                        int(row[1]) if row[1] != "" else None,
                        row[2] or None,
                        row[3] or None,
                        int(row[4]) if row[4] != "" else None,
                        row[5] or None,
                        row[6] or None,
                        row[7] or None,
                        row[8] or None,
                        row[9] or None,
                        int(row[10]) if row[10] != "" else None,
                        int(row[11]) if row[11] != "" else None,
                    )
                    batch.append(rec)
                    if len(batch) >= BATCH_SIZE:
                        cur.executemany(INSERT_SQL, batch)
                        conn.commit()
                        inserted += len(batch)
                        batch.clear()
                if batch:
                    cur.executemany(INSERT_SQL, batch)
                    conn.commit()
                    inserted += len(batch)

        load_secs = time.perf_counter() - t_load_start
        t_idx_start = time.perf_counter()
        with conn.cursor() as cur:
            cur.execute("CREATE INDEX idx_domain ON raw_companies (domain);")
            cur.execute("CREATE INDEX idx_country ON raw_companies (country);")
            cur.execute("SELECT COUNT(*) AS cnt FROM raw_companies;")
            db_count = int(cur.fetchone()["cnt"])
        conn.commit()
        idx_secs = time.perf_counter() - t_idx_start
        return db_count, load_secs, idx_secs
    finally:
        conn.close()


def main() -> None:
    root = get_project_root()
    raw_csv = _resolve_raw_csv(root)
    sample_csv = root / "data" / "raw" / "companies_1m_sample.csv"

    t0 = time.perf_counter()
    total_raw, sampled = sample_to_csv(raw_csv, sample_csv, SAMPLE_SIZE, SEED)
    sample_secs = time.perf_counter() - t0
    print(f"Raw CSV rows: {total_raw:,} | Sampled ({SEED=}): {sampled:,} in {sample_secs:.2f}s")

    db_count, load_secs, idx_secs = load_sample_to_mysql(sample_csv)
    total_secs = time.perf_counter() - t0
    print(f"MySQL raw_companies rows: {db_count:,}")
    print(f"Load time: {load_secs:.2f}s | Index time: {idx_secs:.2f}s | Total: {total_secs:.2f}s")


if __name__ == "__main__":
    main()
