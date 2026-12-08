#!/usr/bin/env bash
set -euo pipefail

# One-command pipeline runner for Prospect DQ Engine (run inside WSL ~/amex-prospecting)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ -f ".venv/bin/activate" ]; then
  source .venv/bin/activate
fi

sudo service mysql start >/dev/null 2>&1 || true

run_step() {
  local label="$1"
  shift
  local start_ts
  start_ts=$(date +%s)
  echo ""
  echo ">>> [$label] Running: $*"
  "$@"
  local end_ts
  end_ts=$(date +%s)
  echo "<<< [$label] Done in $((end_ts - start_ts))s"
}

PIPELINE_START=$(date +%s)

if [ "${1:-}" != "--skip-load" ]; then
  run_step "A1 Load 1M Sample" python src/load_mysql.py
  run_step "A2 Profile Columns" python src/profile_data.py
fi

run_step "A4 Defect Injection (100k)" python src/inject_defects.py
run_step "A5 CRM Extract (200k)" python src/generate_crm.py
run_step "A3 Register 16 DQ Rules" python src/setup_dq_rules.py
run_step "A3/A4 Run DQ Suite & Scorecard" python src/run_dq.py

run_step "B1 Spark Bronze" python spark/bronze.py
run_step "B2 Spark Silver" python spark/silver.py
run_step "B3/B5 Spark Gold" python spark/gold.py
run_step "B4 MySQL vs Spark Parity" python spark/parity_check.py

PIPELINE_END=$(date +%s)
echo ""
echo "=================================================="
echo "Pipeline complete in $((PIPELINE_END - PIPELINE_START))s"
echo "Launch dashboard: streamlit run dashboard/app.py"
echo "=================================================="
