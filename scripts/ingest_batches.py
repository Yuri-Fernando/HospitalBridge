"""Ingest deterministic synthetic batch files over HTTP (localhost by default)."""
import argparse
import hashlib
import json
import re
import urllib.error
import urllib.request
from pathlib import Path


BATCH_FILE = re.compile(r"erp_[ab]_batch_[0-9]{3,}\.json")


def batch_paths(folder: Path) -> list[Path]:
    manifest = folder / "manifest.json"
    if not manifest.is_file():
        return sorted(path for path in folder.iterdir() if BATCH_FILE.fullmatch(path.name))
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    names = metadata.get("files")
    if names is None:  # Original fixture manifests only held the file count.
        return sorted(path for path in folder.iterdir() if BATCH_FILE.fullmatch(path.name))
    if (not isinstance(names, list)
            or any(not isinstance(name, str) or not BATCH_FILE.fullmatch(name) for name in names)
            or len(set(names)) != len(names)
            or len(names) != metadata.get("batch_files")):
        raise ValueError("Invalid synthetic batch manifest")
    files = [folder / name for name in names]
    if not all(path.is_file() for path in files):
        raise ValueError("Synthetic batch manifest references a missing file")
    return files


def ingest_folder(folder: Path, base: str, key: str):
    files = batch_paths(folder)
    if not files:
        raise SystemExit("No synthetic batch files found")
    totals = {"jobs": 0, "records": 0, "resources_written": 0}
    for path in files:
        payload = path.read_bytes()
        source = path.name.split("_batch_")[0]
        digest = hashlib.sha256(payload).hexdigest()[:16]
        request = urllib.request.Request(
            base.rstrip("/") + f"/api/v1/ingest/{source}", data=payload,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                     "Idempotency-Key": f"generated-{path.stem}-{digest}"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.load(response)
        except urllib.error.HTTPError as ex:
            raise SystemExit(f"HTTP {ex.code} ingesting {path.name}; investigate safely") from ex
        print(path.name, body["status"], body["received"], body["resources_written"])
        totals["jobs"] += 1
        totals["records"] += body["received"]
        totals["resources_written"] += body["resources_written"]
    print("TOTAL", json.dumps(totals))
    return totals


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=Path("examples/generated"))
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--key", default="demo-ingest-key")
    a = ap.parse_args()
    ingest_folder(a.input, a.url, a.key)
