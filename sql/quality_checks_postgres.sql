-- HospitalBridge QA queries: PostgreSQL only, synthetic-data POC.
-- Run with an authorized read-only DB role. For non-demo multi-tenant data,
-- always bind :tenant through application-side parameterized SQL.

-- 1. Validated clinical resource inventory per source/type.
SELECT tenant, source, resource_type, COUNT(*) AS n_resources
FROM fhir_resources
WHERE tenant = 'demo'
GROUP BY tenant, source, resource_type
ORDER BY source, resource_type;

-- 2. Find orphan encounters/observations/conditions (must return zero rows).
SELECT child.id, child.resource_type, child.patient_ref
FROM fhir_resources child
LEFT JOIN fhir_resources parent
  ON parent.id = child.patient_ref
 AND parent.tenant = child.tenant
 AND parent.resource_type = 'Patient'
WHERE child.tenant = 'demo'
  AND child.resource_type IN ('Encounter','Observation','Condition')
  AND parent.id IS NULL;

-- 3. Job operational quality: status rates (rejected batches and total accepted).
SELECT source, status,
       COUNT(*) AS batch_count,
       SUM(received) AS input_records,
       SUM(resources_written) AS write_attempts
FROM ingestion_jobs
WHERE tenant = 'demo'
GROUP BY source, status
ORDER BY source, status;

-- 4. FHIR Encounter class and dates from JSON data.
SELECT source,
       LEFT(payload -> 'period' ->> 'start', 10) AS encounter_day,
       payload -> 'class' ->> 'code' AS encounter_class,
       COUNT(*) AS encounters
FROM fhir_resources
WHERE tenant = 'demo' AND resource_type = 'Encounter'
GROUP BY source, encounter_day, encounter_class
ORDER BY encounter_day, source;

-- 5. One patient with encounters across time (tokenized IDs only).
SELECT e.patient_ref, COUNT(*) AS encounters
FROM fhir_resources e
WHERE e.tenant = 'demo' AND e.resource_type = 'Encounter'
GROUP BY e.patient_ref
HAVING COUNT(*) > 1
ORDER BY encounters DESC;
