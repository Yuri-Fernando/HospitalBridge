"""ERP -> canonical -> conservative HL7 FHIR R4-shaped resources."""
from datetime import timezone
from .schemas import CanonicalEncounter, CanonicalMeasurement, SourceA, SourceB
from .security import token


GENDERS = {"M": "male", "F": "female", "O": "other", "U": "unknown"}
CLASSES = {"AMB": "ambulatory", "EMER": "emergency", "IMP": "inpatient encounter"}


def canonical(source: str, record: dict) -> CanonicalEncounter:
    if source == "erp_a":
        r = SourceA.model_validate(record)
        return CanonicalEncounter(
            patient_external=r.id_paciente, gender=GENDERS[r.sexo],
            encounter_external=r.id_atendimento, date=r.dt_entrada,
            encounter_class=r.tipo_atendimento,
            status="finished" if r.status_atendimento == "finalizado" else "in-progress",
            icd10=r.cid_principal,
            measurements=[CanonicalMeasurement(external_id=m.id, loinc=m.codigo_loinc,
                value=m.valor, unit=m.unidade, date=m.data) for m in r.observacoes],
        )
    if source == "erp_b":
        r = SourceB.model_validate(record)
        return CanonicalEncounter(
            patient_external=r.cd_pessoa, gender=GENDERS[r.sexo],
            encounter_external=r.nr_atendimento, date=r.data_admissao,
            encounter_class=r.tp_atendimento,
            status="finished" if r.situacao == "concluido" else "in-progress",
            icd10=r.codigo_diagnostico,
            measurements=[CanonicalMeasurement(external_id=m.id_medida, loinc=m.loinc,
                value=m.resultado, unit=m.unidade, date=m.coletado_em) for m in r.medidas],
        )
    raise ValueError("unsupported source")


def iso(dt) -> str:
    # Always return timezone-aware timestamps, otherwise reject ambiguous local times.
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("timezone_required")
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def resources(source: str, tenant: str, record: CanonicalEncounter, secret: str):
    pid = token("pat", tenant, source, record.patient_external, secret)
    eid = token("enc", tenant, source, record.encounter_external, secret)
    patient = {"resourceType": "Patient", "id": pid, "active": True,
               "gender": record.gender}
    encounter = {
        "resourceType": "Encounter", "id": eid, "status": record.status,
        "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                  "code": record.encounter_class, "display": CLASSES[record.encounter_class]},
        "subject": {"reference": f"Patient/{pid}"},
        "period": {"start": iso(record.date)},
    }
    emitted = [("Patient", patient, pid), ("Encounter", encounter, pid)]
    if record.icd10:
        cid = token("con", tenant, source, record.encounter_external + ":" + record.icd10, secret)
        condition = {"resourceType": "Condition", "id": cid,
                     "subject": {"reference": f"Patient/{pid}"},
                     "encounter": {"reference": f"Encounter/{eid}"},
                     "code": {"coding": [{"system": "http://hl7.org/fhir/sid/icd-10",
                                           "code": record.icd10}]},
                     "recordedDate": iso(record.date)}
        emitted.append(("Condition", condition, pid))
    for m in record.measurements:
        oid = token("obs", tenant, source, record.encounter_external + ":" + m.external_id, secret)
        obs = {
            "resourceType": "Observation", "id": oid, "status": "final",
            "code": {"coding": [{"system": "http://loinc.org", "code": m.loinc}]},
            "subject": {"reference": f"Patient/{pid}"},
            "encounter": {"reference": f"Encounter/{eid}"},
            "effectiveDateTime": iso(m.date),
            "valueQuantity": ({"value": m.value, "unit": m.unit,
                               "system": "http://unitsofmeasure.org", "code": m.unit}
                              if m.unit in {"/min", "Cel", "mm[Hg]", "%", "kg", "mg/dL", "g/dL", "1"}
                              else {"value": m.value, "unit": m.unit}),
        }
        emitted.append(("Observation", obs, pid))
    return emitted
