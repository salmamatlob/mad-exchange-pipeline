"""Run any dbt command with names taken from collect/config/pipeline.yaml (nothing hardcoded).

  python transformation/run_dbt.py debug
  python transformation/run_dbt.py snapshot
  python transformation/run_dbt.py build
  python transformation/run_dbt.py source freshness
"""
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
cfg = yaml.safe_load((ROOT / "collect" / "config" / "pipeline.yaml").read_text(encoding="utf-8"))
dbt_dir = ROOT / "transformation" / "dbt"

env = dict(os.environ,
           GCP_PROJECT_ID=cfg["project_id"],
           GCP_REGION=cfg["region"],
           RAW_DATASET=cfg["raw_dataset"],
           RAW_TABLE=cfg["raw_table"],
           DBT_DATASET=cfg["dbt_dataset"],
           SNAPSHOT_DATASET=cfg["snapshot_dataset"])

dbt = os.environ.get("DBT_EXECUTABLE", "dbt")
cmd = [dbt, *sys.argv[1:], "--project-dir", str(dbt_dir), "--profiles-dir", str(dbt_dir)]
print(">>", " ".join(cmd), flush=True)
sys.exit(subprocess.call(cmd, env=env))
