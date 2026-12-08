"""Create companies_dq_test (100k rows) with 8 injected defect types logged in defect_log."""

import random
import time
import pandas as pd

from db import get_connection, get_engine

SEED = 42
BASE_SAMPLE = 95_000  # + 2,000 exact dupes + 3,000 near dupes = 100,000 total rows

CREATE_TEST_TABLE_SQL = """
CREATE TABLE companies_dq_test (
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

CREATE_DEFECT_LOG_SQL = """
CREATE TABLE defect_log (
    log_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    company_id BIGINT NOT NULL,
    defect_type VARCHAR(64) NOT NULL,
    original_value VARCHAR(255) NULL,
    injected_value VARCHAR(255) NULL,
    INDEX idx_defect_company (company_id),
    INDEX idx_defect_type (defect_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""


def _mutate_name(name: str, idx: int) -> str:
    variants = [
        f"{name} Inc.",
        f"{name} LLC",
        f"{name} Corp.",
        f"{name}, Ltd.",
        f"{name} Group",
    ]
    return variants[idx % len(variants)][:512]


def _corrupt_domain(dom: str, idx: int) -> str:
    mode = idx % 3
    if mode == 0:
        return dom.replace(".", "")  # remove dot
    if mode == 1:
        return f"bad {dom}"  # add space
    return f"{dom.split('.')[0]}.123"  # invalid numeric TLD


def main() -> None:
    t0 = time.perf_counter()
    rng = random.Random(SEED)
    conn = get_connection(autocommit=False)
    engine = get_engine()

    try:
        df = pd.read_sql(
            f"SELECT * FROM raw_companies WHERE company_id <= {BASE_SAMPLE * 10} "
            f"ORDER BY company_id LIMIT {BASE_SAMPLE};",
            engine,
        )
        # Ensure nullable integer columns stay Python int/None safely
        df["founded_year"] = df["founded_year"].astype("Int64")
        df["employees"] = df["employees"].astype("Int64")
        df["total_employees"] = df["total_employees"].astype("Int64")
        df["source_id"] = df["source_id"].astype("Int64")

        # Identify domains that appear once in our base 95k sample so dupes are clean
        dom_counts = df["domain"].dropna().value_counts()
        unique_doms = set(dom_counts[dom_counts == 1].index)
        used_idx: set[int] = set()
        defect_records: list[tuple] = []
        extra_rows: list[dict] = []
        next_id = 1_000_001

        def pick_indices(mask: pd.Series, count: int) -> list[int]:
            candidates = [i for i in df.index[mask].tolist() if i not in used_idx]
            chosen = rng.sample(candidates, count)
            used_idx.update(chosen)
            return chosen

        # 1. Exact duplicates (2,000)
        exact_idx = pick_indices(df["domain"].isin(unique_doms) & df["name"].notna(), 2000)
        for i in exact_idx:
            row = df.loc[i].to_dict()
            row["company_id"] = next_id
            extra_rows.append(row)
            defect_records.append((next_id, "exact_duplicate", str(row["domain"]), str(row["domain"])))
            next_id += 1

        # 2. Near duplicates (3,000) - same domain, mutated name spelling
        near_idx = pick_indices(df["domain"].isin(unique_doms) & df["name"].notna(), 3000)
        for k, i in enumerate(near_idx):
            row = df.loc[i].to_dict()
            orig_name = str(row["name"])
            mut_name = _mutate_name(orig_name, k)
            row["company_id"] = next_id
            row["name"] = mut_name
            extra_rows.append(row)
            defect_records.append((next_id, "near_duplicate", orig_name[:255], mut_name[:255]))
            next_id += 1

        # 3. Missing domain (3,000)
        miss_dom_idx = pick_indices(df["domain"].notna(), 3000)
        for i in miss_dom_idx:
            orig = str(df.at[i, "domain"])
            df.at[i, "domain"] = None
            defect_records.append((int(df.at[i, "company_id"]), "missing_domain", orig[:255], None))

        # 4. Invalid domain (3,000)
        inv_dom_idx = pick_indices(df["domain"].notna(), 3000)
        for k, i in enumerate(inv_dom_idx):
            orig = str(df.at[i, "domain"])
            bad = _corrupt_domain(orig, k)
            df.at[i, "domain"] = bad
            defect_records.append((int(df.at[i, "company_id"]), "invalid_domain", orig[:255], bad[:255]))

        # 5. Inconsistent country (4,000)
        us_variants = ["US", "USA", "U.S.A.", "United States "]
        us_idx = pick_indices(df["country"] == "united states", 4000)
        for k, i in enumerate(us_idx):
            orig = str(df.at[i, "country"])
            bad = us_variants[k % len(us_variants)]
            df.at[i, "country"] = bad
            defect_records.append((int(df.at[i, "company_id"]), "inconsistent_country", orig, bad))

        # 6. Inconsistent industry (4,000)
        ind_map = {
            "information technology and services": ["IT & Services", "it_services", "Info Tech / Services"],
            "marketing and advertising": ["Marketing & Advertising", "marketing/ads", "  Marketing and Advertising  "],
            "construction": ["Construction & Civil", "CONSTRUCTION", "construction_services"],
        }
        ind_idx = pick_indices(df["industry"].isin(list(ind_map.keys())), 4000)
        for k, i in enumerate(ind_idx):
            orig = str(df.at[i, "industry"])
            choices = ind_map[orig]
            bad = choices[k % len(choices)]
            df.at[i, "industry"] = bad
            defect_records.append((int(df.at[i, "company_id"]), "inconsistent_industry", orig[:255], bad[:255]))

        # 7. Impossible size (2,000)
        size_idx = pick_indices(df["employees"].notna() & (df["employees"] > 0), 2000)
        bad_sizes = [-1, -25, -500, 0]
        for k, i in enumerate(size_idx):
            orig = str(df.at[i, "employees"])
            bad = bad_sizes[k % len(bad_sizes)]
            df.at[i, "employees"] = bad
            defect_records.append((int(df.at[i, "company_id"]), "impossible_size", orig, str(bad)))

        # 8. Impossible year (2,000)
        year_idx = pick_indices(df["founded_year"].notna() & (df["founded_year"] >= 1800) & (df["founded_year"] <= 2022), 2000)
        bad_years = [1650, 1740, 2029, 2099]
        for k, i in enumerate(year_idx):
            orig = str(df.at[i, "founded_year"])
            bad = bad_years[k % len(bad_years)]
            df.at[i, "founded_year"] = bad
            defect_records.append((int(df.at[i, "company_id"]), "impossible_year", orig, str(bad)))

        full_df = pd.concat([df, pd.DataFrame(extra_rows)], ignore_index=True)

        def to_py(val: object) -> object:
            if pd.isna(val):
                return None
            if hasattr(val, "item"):
                return val.item()
            return val

        cols = list(full_df.columns)
        placeholders = ", ".join(["%s"] * len(cols))
        col_list = ", ".join(cols)
        insert_test_sql = f"INSERT INTO companies_dq_test ({col_list}) VALUES ({placeholders})"

        rows_tuples = [tuple(to_py(v) for v in row) for row in full_df.itertuples(index=False, name=None)]

        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS companies_dq_test;")
            cur.execute("DROP TABLE IF EXISTS defect_log;")
            cur.execute(CREATE_TEST_TABLE_SQL)
            cur.execute(CREATE_DEFECT_LOG_SQL)

            for start in range(0, len(rows_tuples), 10_000):
                cur.executemany(insert_test_sql, rows_tuples[start : start + 10_000])
            cur.execute("CREATE INDEX idx_dq_test_domain ON companies_dq_test (domain);")

            cur.executemany(
                "INSERT INTO defect_log (company_id, defect_type, original_value, injected_value) VALUES (%s, %s, %s, %s)",
                defect_records,
            )
        conn.commit()

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM companies_dq_test;")
            test_cnt = cur.fetchone()["cnt"]
            cur.execute("SELECT defect_type, COUNT(*) AS cnt FROM defect_log GROUP BY defect_type ORDER BY defect_type;")
            breakdown = cur.fetchall()

        elapsed = time.perf_counter() - t0
        print(f"companies_dq_test rows: {test_cnt:,} | defect_log rows: {len(defect_records):,} in {elapsed:.2f}s")
        for b in breakdown:
            print(f"  - {b['defect_type']}: {b['cnt']:,}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
