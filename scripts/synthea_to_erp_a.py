"""Restricted Synthea FHIR R4 Bundle converter (offline, synthetic-only).

Maps Patient, Encounter, and numeric LOINC Observation to fictional ERP-A.
Not a general-purpose FHIR importer; deliberately skips unsupported resources.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

LOINC = re.compile(r"^[0-9]+-[0-9]$")
GENDER = {"male": "M", "female": "F", "other": "O", "unknown": "U"}


def canonical_ref(ref: str | None, aliases: dict[str, str]) -> str | None:
    if not ref:
        return None
    return aliases.get(ref, ref.rsplit("/", 1)[-1])


def convert_bundle(bundle: dict) -> dict:
    if bundle.get("resourceType") != "Bundle" or not isinstance(bundle.get("entry"), list):
        raise ValueError("FHIR Bundle entry list required")
    entries = [x for x in bundle["entry"] if isinstance(x, dict)
               and isinstance(x.get("resource"), dict)]
    aliases = {}
    for entry in entries:
        r = entry["resource"]
        if r.get("id"):
            aliases[entry.get("fullUrl", "")] = r["id"]
            aliases[f"{r.get('resourceType')}/{r['id']}"] = r["id"]
    patients = {r["id"]: r for x in entries for r in [x["resource"]]
                if r.get("resourceType") == "Patient" and r.get("id")}
    observations = defaultdict(list)
    for e in entries:
        r = e["resource"]
        if r.get("resourceType") != "Observation" or "valueQuantity" not in r:
            continue
        coding = r.get("code", {}).get("coding", [])
        loinc = next((x.get("code") for x in coding if x.get("system") == "http://loinc.org"
                      and LOINC.fullmatch(x.get("code", ""))), None)
        value = r["valueQuantity"].get("value")
        if not loinc or not isinstance(value, (float, int)) or isinstance(value, bool):
            continue
        ref = canonical_ref(r.get("encounter", {}).get("reference"), aliases)
        if not ref or not r.get("effectiveDateTime"):
            continue
        observations[ref].append({"id": str(r.get("id", "obs")),
                                  "codigo_loinc": loinc, "valor": value,
                                  "unidade": r["valueQuantity"].get("code")
                                  or r["valueQuantity"].get("unit") or "1",
                                  "data": r["effectiveDateTime"]})
    records = []
    for e in entries:
        r = e["resource"]
        if r.get("resourceType") != "Encounter" or not r.get("id"):
            continue
        pat = canonical_ref(r.get("subject", {}).get("reference"), aliases)
        if not pat or pat not in patients:
            continue
        date = r.get("period", {}).get("start")
        if not date:
            continue
        kind = r.get("class", {}).get("code", "AMB")
        if kind not in {"AMB", "EMER", "IMP"}:
            kind = "AMB"
        # Do not attempt coding-system equivalence for arbitrary SNOMED conditions.
        records.append({"id_paciente": str(pat),
                        "sexo": GENDER.get(patients[pat].get("gender"), "U"),
                        "id_atendimento": str(r["id"]), "dt_entrada": date,
                        "tipo_atendimento": kind,
                        "status_atendimento": "finalizado" if r.get("status") == "finished"
                        else "em_andamento",
                        "cid_principal": None,
                        "observacoes": observations.get(r["id"], [])[:25]})
    if not records:
        raise ValueError("No compatible Encounter found; inspect Bundle references and dates")
    return {"records": records[:100]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Input must be synthetic Synthea FHIR R4 only")
    ap.add_argument("input", type=Path)
    ap.add_argument("--output", type=Path, default=Path("examples/synthea_converted.json"))
    o = ap.parse_args()
    result = convert_bundle(json.loads(o.input.read_text(encoding="utf-8")))
    o.output.parent.mkdir(parents=True, exist_ok=True)
    o.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Converted {len(result['records'])} compatible synthetic encounter(s) to {o.output}")
