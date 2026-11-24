# Sources and specification notes

Validated public references reviewed for the initial architecture. These sources do not authorize claims about proprietary Tasy/MV schemas.

1. **HL7 FHIR R4** — [FHIR R4 specification](https://hl7.org/fhir/R4/) · [Patient](https://hl7.org/fhir/R4/patient.html) · [Encounter](https://hl7.org/fhir/R4/encounter.html) · [Observation](https://hl7.org/fhir/R4/observation.html) · [Condition](https://hl7.org/fhir/R4/condition.html) · [RESTful API](https://hl7.org/fhir/R4/http.html). We use only selected structural elements, not an official conformance validator.
2. **Synthea** — [Official repository](https://github.com/synthetichealth/synthea) · [Documentation](https://synthetichealth.github.io/synthea/) · [Sample downloads](https://synthetichealth.github.io/downloads.html). Synthetic patient population generator supporting FHIR R4. Dataset download and generation are separate user actions and have not been run as part of the MVP.
3. **Databricks** — [Medallion lakehouse](https://docs.databricks.com/aws/en/lakehouse/medallion) · [Architecture](https://docs.databricks.com/aws/en/getting-started/architecture). Bronze/Silver/Gold is an architectural pattern, not proof of a connected Databricks workspace.
4. **LGPD** — [Lei 13.709/2018](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm) · [Ministério da Saúde — LGPD](https://www.gov.br/saude/pt-br/acesso-a-informacao/lgpd) · [Guia de boas práticas](https://www.gov.br/governodigitalseguro/pt-br/privacidade-e-seguranca/guias/guia_lgpd.pdf). Pseudonymization is not equivalent to irreversible anonymization.
5. **Brazilian public health datasets** — [DATASUS — portal](https://datasus.saude.gov.br/) · [Dados Abertos Saúde](https://dadosabertos.saude.gov.br/). CNES and SIH integration is roadmap-only, requiring specific layout and provenance validation before implementation.

**Clinical code set caution:** SNOMED CT, LOINC, ICD-10 and UCUM each have distinct semantics and distribution/licensing constraints. This POC accepts a restricted LOINC code shape and codes ICD-10 text as supplied by the fictional source; do not assert terminology conformance from regex matches alone.
