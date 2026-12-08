"""Generate synthetic ~200k crm_accounts table from raw_companies with planned mismatches."""

import random
import time
import pandas as pd

from db import get_connection, get_engine

SEED = 42
SOURCE_SAMPLE = 200_000
DROP_IN_CRM = 20_000        # present in master, omitted from CRM -> missing_in_crm
CRM_ONLY_ADD = 20_000       # synthetic CRM-only rows -> missing_in_master
CONFLICT_INDUSTRY = 15_000  # industry differs
CONFLICT_SIZE = 15_000      # employees differs
CONFLICT_BOTH = 5_000       # both differ

CREATE_CRM_SQL = """
CREATE TABLE crm_accounts (
    crm_id BIGINT NOT NULL PRIMARY KEY,
    domain VARCHAR(255) NOT NULL,
    account_name VARCHAR(512) NULL,
    industry VARCHAR(255) NULL,
    country VARCHAR(120) NULL,
    employees INT NULL,
    crm_updated_at DATE NOT NULL,
    INDEX idx_crm_domain (domain)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
"""


def main() -> None:
    t0 = time.perf_counter()
    rng = random.Random(SEED)
    conn = get_connection(autocommit=False)
    engine = get_engine()

    try:
        # Sample 200k companies with unique non-null domains from raw_companies
        df = pd.read_sql(
            """
            SELECT company_id, name, domain, industry, country, employees
            FROM raw_companies
            WHERE domain IS NOT NULL
            ORDER BY company_id
            LIMIT 250000;
            """,
            engine,
        )
        df = df.drop_duplicates(subset=["domain"], keep="first").head(SOURCE_SAMPLE).reset_index(drop=True)

        # Keep 180k in CRM (20k dropped -> missing_in_crm)
        keep_df = df.iloc[DROP_IN_CRM:].copy().reset_index(drop=True)
        alt_industries = [
            "financial services",
            "computer software",
            "retail",
            "hospital & health care",
            "management consulting",
        ]

        idx_pool = list(range(len(keep_df)))
        rng.shuffle(idx_pool)

        ind_idx = idx_pool[:CONFLICT_INDUSTRY]
        size_idx = idx_pool[CONFLICT_INDUSTRY : CONFLICT_INDUSTRY + CONFLICT_SIZE]
        both_idx = idx_pool[CONFLICT_INDUSTRY + CONFLICT_SIZE : CONFLICT_INDUSTRY + CONFLICT_SIZE + CONFLICT_BOTH]

        def flip_industry(cur_ind: object, k: int) -> str:
            cand = alt_industries[k % len(alt_industries)]
            if cur_ind == cand:
                cand = alt_industries[(k + 1) % len(alt_industries)]
            return cand

        for k, i in enumerate(ind_idx):
            keep_df.at[i, "industry"] = flip_industry(keep_df.at[i, "industry"], k)

        for i in size_idx:
            cur_emp = int(keep_df.at[i, "employees"] or 1)
            keep_df.at[i, "employees"] = max(1, cur_emp + 50)

        for k, i in enumerate(both_idx):
            keep_df.at[i, "industry"] = flip_industry(keep_df.at[i, "industry"], k)
            cur_emp = int(keep_df.at[i, "employees"] or 1)
            keep_df.at[i, "employees"] = max(1, cur_emp + 75)

        crm_rows: list[tuple] = []
        crm_id = 1
        for row in keep_df.itertuples(index=False, name=None):
            _, name, domain, industry, country, employees = row
            day = f"2026-{(crm_id % 11) + 1:02d}-{(crm_id % 28) + 1:02d}"
            crm_rows.append((
                crm_id,
                str(domain),
                str(name) if pd.notna(name) else None,
                str(industry) if pd.notna(industry) else None,
                str(country) if pd.notna(country) else None,
                int(employees) if pd.notna(employees) else None,
                day,
            ))
            crm_id += 1

        # Add 20k CRM-only accounts
        for k in range(1, CRM_ONLY_ADD + 1):
            crm_rows.append((
                crm_id,
                f"crm-prospect-{k:05d}.example",
                f"CRM Only Account {k:05d}",
                alt_industries[k % len(alt_industries)],
                "united states",
                10 + (k % 200),
                "2026-11-15",
            ))
            crm_id += 1

        insert_sql = """
            INSERT INTO crm_accounts (
                crm_id, domain, account_name, industry, country, employees, crm_updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS crm_accounts;")
            cur.execute(CREATE_CRM_SQL)
            for start in range(0, len(crm_rows), 20_000):
                cur.executemany(insert_sql, crm_rows[start : start + 20_000])
        conn.commit()

        elapsed = time.perf_counter() - t0
        print(
            f"crm_accounts loaded: {len(crm_rows):,} rows in {elapsed:.2f}s "
            f"(matched={len(keep_df):,}, crm_only={CRM_ONLY_ADD:,}, "
            f"planned_conflicts={CONFLICT_INDUSTRY + CONFLICT_SIZE + CONFLICT_BOTH:,})"
        )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
