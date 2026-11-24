"""Deterministic, hand-designed synthetic records. NOT Synthea output.

Generate enough realistic-shape fake records to exercise a source mapping ETL.
Every payload represents a fictional individual; all IDs start with SYN-.
"""
import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

CODES = ["J06.9", "I10", "E11.9", "R51", "Z00.0"]
LOINC = [("8867-4", "/min", 65, 110), ("8310-5", "Cel", 36.0, 38.5),
         ("2339-0", "mg/dL", 75, 165)]


def make_batches(count: int = 240, seed: int = 42, max_batch: int = 80) -> list[tuple[str, dict]]:
    if not 1 <= count <= 10000 or not 1 <= max_batch <= 100:
        raise ValueError("count must be 1..10000; max_batch 1..100")
    rng = random.Random(seed)
    base = datetime(2026, 11, 1, 8, 0, tzinfo=timezone(timedelta(hours=-3)))
    queues = {"erp_a": [], "erp_b": []}
    for index in range(count):
        source = "erp_a" if index % 2 == 0 else "erp_b"
        pid = f"SYN-{source.upper()}-PAT-{index % 70:04d}"
        eid = f"SYN-{source.upper()}-ENC-{index:06d}"
        date = (base + timedelta(minutes=35 * index)).isoformat()
        kind = rng.choice(["AMB", "AMB", "EMER", "IMP"])
        status = rng.choice([True, False])
        code = rng.choice(CODES + [None])
        measure_id, unit, minimum, maximum = rng.choice(LOINC)
        measure = round(rng.uniform(minimum, maximum), 1)
        if source == "erp_a":
            item = {"id_paciente": pid, "sexo": rng.choice(["M", "F", "U"]),
                    "id_atendimento": eid, "dt_entrada": date,
                    "tipo_atendimento": kind,
                    "status_atendimento": "finalizado" if status else "em_andamento",
                    "cid_principal": code,
                    "observacoes": [{"id": f"SYN-A-OBS-{index}", "codigo_loinc": measure_id,
                                     "valor": measure, "unidade": unit, "data": date}]}
        else:
            item = {"cd_pessoa": pid, "sexo": rng.choice(["M", "F", "U"]),
                    "nr_atendimento": eid, "data_admissao": date,
                    "tp_atendimento": kind,
                    "situacao": "concluido" if status else "aberto",
                    "codigo_diagnostico": code,
                    "medidas": [{"id_medida": f"SYN-B-OBS-{index}", "loinc": measure_id,
                                "resultado": measure, "unidade": unit, "coletado_em": date}]}
        queues[source].append(item)
    return [(source, {"records": records[start:start + max_batch]})
            for source, records in queues.items()
            for start in range(0, len(records), max_batch)]


def write_batches(output: Path, count=240, seed=42):
    output.mkdir(parents=True, exist_ok=True)
    written = []
    serials = {"erp_a": 0, "erp_b": 0}
    for source, batch in make_batches(count=count, seed=seed):
        serials[source] += 1
        path = output / f"{source}_batch_{serials[source]:03d}.json"
        path.write_text(json.dumps(batch, indent=2), encoding="utf-8")
        written.append(str(path))
    (output / "manifest.json").write_text(json.dumps(
        {"dataset": "handcrafted-random-generator-synthetic-only-not-synthea",
         "count": count, "seed": seed, "batch_files": len(written),
         "files": [Path(path).name for path in written]}, indent=2), encoding="utf-8")
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=240)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output", type=Path, default=Path("examples/generated"))
    args = ap.parse_args()
    written = write_batches(args.output, args.count, args.seed)
    print(json.dumps({"files": len(written), "records": args.count, "seed": args.seed}))
