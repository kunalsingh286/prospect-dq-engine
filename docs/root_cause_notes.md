# Root-Cause Analysis (RCA): Top 5 Data Quality & Reconciliation Issues

---

## Issue 1: Missing Website Domains (`R02`)
- **DQ Rule / Reconciliation Class:** `R02_missing_domain` (Completeness, `HIGH`)
- **Measured Impact:** `230,054 / 1,000,000` rows (`23.01%`) in `raw_companies`
- **Root Cause:** Long-tail sole proprietorships and micro-businesses (`1 - 10` size range) frequently lack a registered corporate web domain in the People Data Labs scrape.
- **Impact on Commercial Prospecting:** Domain is the primary entity-resolution key across CRM, billing, and enrichment feeds; missing domains block automated dedupe and cause rep research overhead.
- **Recommended Fix:** Quarantine `NULL`/blank domains in Silver (`silver_quarantine`: `230,563` total quarantined) before Gold scoring, and route `linkedin_url` (`100%` populated) to a secondary domain-enrichment queue.

## Issue 2: Zero Current Employees vs. Active Size Band (`R08` & `R15`)
- **DQ Rule / Reconciliation Class:** `R08_impossible_employees` (`HIGH`) and `R15_size_employee_mismatch` (`LOW`)
- **Measured Impact:** `203,247 / 1,000,000` rows (`20.32%`) have `employees = 0` despite `size_range = '1 - 10'` and `total_employees >= 1`
- **Root Cause:** Stale or unlinked employee-profile counts in the upstream LinkedIn-derived feed default active headcount to `0` when no current profile matches the company page.
- **Impact on Commercial Prospecting:** Understates company size in prioritization and breaks filter thresholds (`employees > 0`), silently hiding `20%` of valid SMB prospects.
- **Recommended Fix:** Nullify `employees <= 0` in Silver (`employees_clean`), fall back to `size_range` midpoint for tiering in Backlog P2, and flag `employees = 0` for re-crawl.

## Issue 3: Duplicate & Near-Duplicate Domains (`R10`, `R11`, `R12`)
- **DQ Rule / Reconciliation Class:** `R11_duplicate_domain` (`HIGH`), `R10` (`45` exact), `R12` (`935` near-duplicate)
- **Measured Impact:** `980` duplicate rows in `raw_companies` (`0.1272%` of valid-domain rows in Spark Silver) — e.g. `asia.com` (3), `filter-comunicacion.com` (3), `vodamail.co.za` (3); `5,006` in `companies_dq_test` (`100%` recall on `2,000` exact + `3,000` near-duplicate planted bugs).
- **Root Cause:** Multiple regional offices, legal entity suffixes (`Inc.`, `LLC`, `Ltd.`), and case/accent differences (`laramée.be` vs `laramee.be`) ingest without canonical URL stripping or survivorship rules.
- **Impact on Commercial Prospecting:** Two sales reps call the same account, inflating TAM counts and distorting pipeline attribution.
- **Recommended Fix:** Strip protocols/`www.`/paths, enforce `ROW_NUMBER()` survivorship (`employees_clean DESC NULLS LAST, completeness_score DESC, company_id ASC`), reducing Silver duplicate rate from `0.1272%` to `0.00%`.

## Issue 4: Malformed & Internationalized Domains (`R06`)
- **DQ Rule / Reconciliation Class:** `R06_invalid_domain_format` (`HIGH`)
- **Measured Impact:** `509` rows (`0.05%`) in `raw_companies` (e.g., comma typos `www,brinks.com.ar`, `northyorksfire,gov.uk`, and IDN characters `españaduero.es`, `öob.se`).
- **Root Cause:** Unvalidated user/web-form entries substitute commas for dots (`www,`), while ASCII regex flags non-punycode IDN domains.
- **Impact on Commercial Prospecting:** Breaks CRM joins and bounces domain-based enrichment/email outreach.
- **Recommended Fix:** Auto-repair `,` → `.` only after TLD validation or quarantine (`silver_quarantine`), and convert IDN domains to Punycode (`xn--...`) before regex validation.

## Issue 5: Master vs. CRM Sync Drops & Attribute Conflicts (`Q9`–`Q12`)
- **DQ Rule / Reconciliation Class:** Reconciliation (`missing_in_crm`: `589,908`; `missing_in_master`: `20,000`; `attribute_conflict`: `35,026`)
- **Measured Impact:** Among `180,040` matched Master–CRM rows, `35,026` (`19.45%`) conflict on `industry` (`15,019`), `employees` (`15,004`), or both (`5,003`), while `20,000` CRM accounts lack vendor master backing.
- **Root Cause:** Asynchronous batch syncs drop new vendor accounts, reps manually override CRM industry/headcount fields, and duplicate master domains fan out `180,000` CRM accounts into `180,040` matched rows.
- **Impact on Commercial Prospecting:** Sales reps see different company sizes in CRM vs. analytics dashboards, undermining trust in priority tiers.
- **Recommended Fix:** Reconcile CRM against deduplicated Silver (`silver_companies`) on normalized domain, enforce CRM-vs-Master precedence rules per field, and alert when conflict rate exceeds `5%`.

---

## MySQL vs. Spark SQL Parity Notes (`spark/parity_check.py`)

| Check | MySQL Count | Spark SQL Count | Delta | Explanation |
| --- | ---: | ---: | ---: | --- |
| Total raw rows | 1,000,000 | 1,000,000 | 0 | Matched after adding `.option("multiLine", "true")` in Spark CSV reader (without it, 4 quoted newlines inflated Spark to `1,000,004`) |
| `R02` Missing domain | 230,054 | 230,054 | 0 | Exact match |
| `R03` Missing industry | 40,325 | 40,325 | 0 | Exact match |
| `R04` Missing country | 327,326 | 327,326 | 0 | Exact match |
| `R05` Missing founded year | 503,371 | 503,371 | 0 | Exact match |
| `R06` Invalid domain (`REGEXP` vs `RLIKE`) | 509 | 509 | 0 | Exact match once Spark SQL regex escaped `\\.` properly |
| `R08` Impossible employee count | 203,247 | 203,247 | 0 | Exact match |
| `R09` Impossible founded year | 1 | 1 | 0 | Exact match (`1789`) |
| `R11` Duplicate domains | 980 | 979 | -1 | MySQL `utf8mb4_unicode_ci` treats `laramée.be` = `laramee.be`; Spark binary UTF-8 keeps them distinct |
