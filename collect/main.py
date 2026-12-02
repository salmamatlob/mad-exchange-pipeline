"""Collect: Bank Al-Maghrib exchange rates -> GCS (landing, 1 file per new version) -> BigQuery raw.

Idempotent / incremental:
  * the payload of each (endpoint, publication day) is hashed (sha256);
  * the landing file is gs://<bucket>/<prefix>/<endpoint>/rate_date=<day>/<hash>.json
  * if that exact file already exists, nothing changed -> skip (no upload, no BigQuery job);
  * otherwise the file is written (= history) and the BigQuery rows of that
    (endpoint, day) are replaced (DELETE + load), so re-runs never duplicate rows.

Robust:
  * respects the API rate limit (pause between calls, waits and retries on HTTP 429);
  * retries on network errors (DNS / connection / timeout).

Usage:
  python collect/main.py                # last 10 days (backfill + today)
  python collect/main.py --days 3
  python collect/main.py --date 2026-11-27
"""
import argparse
import hashlib
import json
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml
from dotenv import load_dotenv
from google.cloud import bigquery, storage

HERE = Path(__file__).resolve().parent
CONFIG = yaml.safe_load((HERE / "config" / "pipeline.yaml").read_text(encoding="utf-8"))
load_dotenv(HERE / ".env")

CALL_PAUSE_SECONDS = 13   # free plan: ~5 calls per minute -> stay below the limit
MAX_RETRIES = 4


def fetch(endpoint: str, day: date) -> list:
    """Call one Bank Al-Maghrib endpoint for one day. Returns [] on holidays / no data."""
    key = os.environ.get("BAM_API_KEY")
    if not key:
        raise SystemExit("BAM_API_KEY is missing: copy collect/.env.example to collect/.env")

    for attempt in range(1, MAX_RETRIES + 1):
        time.sleep(CALL_PAUSE_SECONDS)
        try:
            resp = requests.get(
                f"{CONFIG['api']['base_url']}/{endpoint}",
                params={"date": day.isoformat()},
                headers={"Ocp-Apim-Subscription-Key": key, "Cache-Control": "no-cache"},
                timeout=30,
            )
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as err:
            print(f"[network] {endpoint} {day}: {type(err).__name__}, retrying in 20s (attempt {attempt}/{MAX_RETRIES})")
            time.sleep(20)
            continue
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", 60)) + 2
            print(f"[rate limit] {endpoint} {day}: waiting {wait}s (attempt {attempt}/{MAX_RETRIES})")
            time.sleep(wait)
            continue
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else []

    raise SystemExit(f"{endpoint} {day}: still failing after {MAX_RETRIES} attempts, try again in a few minutes.")


def to_rows(endpoint: str, records: list, source_file: str, now: str) -> list:
    rows = []
    for r in records:
        ts = r.get("date")
        rows.append({
            "endpoint": endpoint,
            "lib_devise": r.get("libDevise"),
            "unite_devise": r.get("uniteDevise"),
            "achat_clientele": r.get("achatClientele"),
            "vente_clientele": r.get("venteClientele"),
            "moyen": r.get("moyen"),
            "rate_ts": ts,
            "rate_date": ts[:10],
            "source_file": source_file,
            "ingested_at": now,
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=10, help="how many days back to collect")
    parser.add_argument("--date", help="collect one specific day (YYYY-MM-DD)")
    args = parser.parse_args()

    days = [date.fromisoformat(args.date)] if args.date else [
        date.today() - timedelta(days=i) for i in range(args.days)
    ]

    gcs = storage.Client(project=CONFIG["project_id"])
    bucket = gcs.bucket(CONFIG["bucket_name"])
    bq = bigquery.Client(project=CONFIG["project_id"], location=CONFIG["region"])
    table_id = f"{CONFIG['project_id']}.{CONFIG['raw_dataset']}.{CONFIG['raw_table']}"
    schema = bq.get_table(table_id).schema

    loaded = skipped = 0
    for endpoint in CONFIG["api"]["endpoints"]:
        for day in sorted(days):
            if day.weekday() >= 5:          # no publication on Saturday / Sunday
                continue
            records = fetch(endpoint, day)
            if not records:
                print(f"[skip] {endpoint} {day}: no rates published")
                continue

            # the API may answer with the previous publication: group by the day it returns
            by_day = {}
            for r in records:
                by_day.setdefault(r["date"][:10], []).append(r)

            for rate_day, recs in by_day.items():
                payload = json.dumps(sorted(recs, key=lambda r: r["libDevise"]),
                                     sort_keys=True, ensure_ascii=False)
                digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
                blob_name = f"{CONFIG['landing_prefix']}/{endpoint}/rate_date={rate_day}/{digest}.json"
                blob = bucket.blob(blob_name)

                if blob.exists():
                    print(f"[unchanged] {endpoint} {rate_day} -> skip")
                    skipped += 1
                    continue

                blob.upload_from_string(payload, content_type="application/json")
                source = f"gs://{CONFIG['bucket_name']}/{blob_name}"
                now = datetime.now(timezone.utc).isoformat()

                # replace this (endpoint, day) slice -> re-running never duplicates rows
                bq.query(
                    f"DELETE FROM `{table_id}` WHERE endpoint = @ep AND rate_date = @d",
                    job_config=bigquery.QueryJobConfig(query_parameters=[
                        bigquery.ScalarQueryParameter("ep", "STRING", endpoint),
                        bigquery.ScalarQueryParameter("d", "DATE", rate_day),
                    ]),
                ).result()
                bq.load_table_from_json(
                    to_rows(endpoint, recs, source, now), table_id,
                    job_config=bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_APPEND"),
                ).result()
                print(f"[loaded] {endpoint} {rate_day}: {len(recs)} rows <- {source}")
                loaded += 1

    print(f"done: {loaded} slices loaded, {skipped} unchanged")


if __name__ == "__main__":
    main()