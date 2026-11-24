"""Human-readable mapping catalog, not vendor documentation."""
MAPPINGS = [
    {"canonical": "patient_external", "erp_a": "id_paciente", "erp_b": "cd_pessoa",
     "fhir": "Patient.id", "rule": "HMAC-SHA256 pseudonymization, tenant+source scoped"},
    {"canonical": "gender", "erp_a": "sexo", "erp_b": "sexo",
     "fhir": "Patient.gender", "rule": "M/F/O/U to male/female/other/unknown"},
    {"canonical": "encounter_external", "erp_a": "id_atendimento",
     "erp_b": "nr_atendimento", "fhir": "Encounter.id",
     "rule": "HMAC-SHA256 pseudonymization"},
    {"canonical": "date", "erp_a": "dt_entrada", "erp_b": "data_admissao",
     "fhir": "Encounter.period.start", "rule": "ISO 8601 time-zone aware to UTC"},
    {"canonical": "encounter_class", "erp_a": "tipo_atendimento",
     "erp_b": "tp_atendimento", "fhir": "Encounter.class",
     "rule": "Supported AMB/EMER/IMP code subset"},
    {"canonical": "icd10", "erp_a": "cid_principal", "erp_b": "codigo_diagnostico",
     "fhir": "Condition.code", "rule": "Represent as source-supplied ICD-10 code; not terminology validated"},
    {"canonical": "observations", "erp_a": "observacoes[]", "erp_b": "medidas[]",
     "fhir": "Observation", "rule": "LOINC-coded valueQuantity; basic syntax only"},
]
