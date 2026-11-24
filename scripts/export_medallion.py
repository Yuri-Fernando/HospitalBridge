"""Export only normalized, tokenized resources and operational metadata.

Bronze: allowed staging metadata, NOT source raw payload (intentional privacy restriction).
Silver: valid normalized resource records; Gold: encounter counts grouped by date/class.
No claim of irreversibly anonymous data: tokenized rows remain potentially personal data.
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from sqlalchemy import select
from hospitalbridge.config import database_url
from hospitalbridge.database import Job, Resource, make_engine, session_factory


def run(output: Path, url: str, tenant: str):
    output.mkdir(parents=True, exist_ok=True)
    engine = make_engine(url)
    try:
        with engine.connect() as connection:
            if engine.dialect.name == "postgresql":
                connection = connection.execution_options(isolation_level="REPEATABLE READ")
            else:
                # Python 3.10's SQLite driver does not begin a transaction on SELECT.
                connection.exec_driver_sql("BEGIN")
            with session_factory(engine)(bind=connection) as db:
                jobs = db.scalars(select(Job).where(Job.tenant == tenant).order_by(Job.id)).all()
                entities = db.scalars(select(Resource).where(Resource.tenant == tenant)
                                      .order_by(Resource.resource_type, Resource.id)).all()
    finally:
        engine.dispose()

    with (output / "bronze_jobs.ndjson").open("w", encoding="utf-8") as handle:
        for j in jobs:
            event = {"job_id": j.id, "source": j.source, "status": j.status,
                     "received": j.received, "resources_written": j.resources_written,
                     "created_at": j.created_at.isoformat()}
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    with (output / "silver_fhir.ndjson").open("w", encoding="utf-8") as handle:
        for e in entities:
            row = {"id": e.id, "tenant": e.tenant, "source": e.source,
                   "resource_type": e.resource_type, "patient_ref": e.patient_ref,
                   "payload": e.payload}
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    encounters = [e for e in entities if e.resource_type == "Encounter"]
    counts = Counter((e.payload["period"]["start"][:10], e.payload["class"]["code"],
                      e.source) for e in encounters)
    with (output / "gold_encounters_daily.csv").open("w", newline="", encoding="utf-8") as handle:
        w = csv.writer(handle)
        w.writerow(["date", "encounter_class", "source", "count"])
        for (date, kind, source), count in sorted(counts.items()):
            w.writerow([date, kind, source, count])
    summary = {"tenant": tenant, "jobs": len(jobs), "resources": len(entities),
               "encounters": len(encounters), "groups": len(counts)}
    (output / "manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=Path("exports"))
    ap.add_argument("--tenant", default="demo")
    ap.add_argument("--db-url", default=database_url())
    opts = ap.parse_args()
    run(opts.output, opts.db_url, opts.tenant)
