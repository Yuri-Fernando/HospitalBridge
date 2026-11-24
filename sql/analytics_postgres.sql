-- Demonstrative materialization query for a hospital data quality operations dashboard.
-- This is NOT a clinical diagnosis or decision support indicator.
WITH counts AS (
  SELECT tenant,
         COUNT(*) FILTER (WHERE resource_type = 'Patient') AS patients,
         COUNT(*) FILTER (WHERE resource_type = 'Encounter') AS encounters,
         COUNT(*) FILTER (WHERE resource_type = 'Observation') AS observations,
         COUNT(*) FILTER (WHERE resource_type = 'Condition') AS conditions
  FROM fhir_resources
  GROUP BY tenant
),
jobs AS (
  SELECT tenant,
         COUNT(*) AS total_jobs,
         COUNT(*) FILTER (WHERE status = 'completed') AS completed_jobs,
         COUNT(*) FILTER (WHERE status = 'quarantined') AS quarantined_jobs
  FROM ingestion_jobs
  GROUP BY tenant
)
SELECT c.tenant, c.patients, c.encounters, c.observations, c.conditions,
       COALESCE(j.total_jobs, 0) AS total_jobs,
       COALESCE(j.quarantined_jobs, 0) AS quarantined_jobs,
       CASE WHEN COALESCE(j.total_jobs, 0) = 0 THEN NULL
         ELSE ROUND(100.0 * j.completed_jobs / j.total_jobs, 2)
       END AS successful_batch_pct
FROM counts c LEFT JOIN jobs j USING (tenant)
WHERE c.tenant = 'demo';
