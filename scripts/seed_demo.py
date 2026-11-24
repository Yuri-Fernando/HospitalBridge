"""POST synthetic demo payloads to a running API (stdlib, no requests dependency)."""
import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def seed(base: str, key: str):
    for source in ("erp_a", "erp_b"):
        payload = (ROOT / "examples" / f"{source}.json").read_bytes()
        req = urllib.request.Request(
            base.rstrip("/") + f"/api/v1/ingest/{source}", data=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                     "Idempotency-Key": f"demo-seed-{source}-v1"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                print(source, json.load(res))
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"{source}: HTTP {exc.code}: {exc.read().decode()}") from exc


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--key", default="demo-ingest-key", help="Demo environment only")
    args = parser.parse_args()
    seed(args.url, args.key)
