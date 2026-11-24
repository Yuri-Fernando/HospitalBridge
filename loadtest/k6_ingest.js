import http from 'k6/http';
import { check, sleep } from 'k6';
// LOCAL DEMO ONLY. Set: HB_URL, HB_API_KEY and inject payload from file if desired.
export const options = { vus: 2, duration: '15s' };
export default function () {
  const now = Date.now();
  const n = `${__VU}-${__ITER}-${now}`;
  const record = { records: [{ id_paciente: `SYN-${n}`, sexo: 'U', id_atendimento: `ENC-${n}`,
    dt_entrada: '2026-11-23T11:00:00-03:00', tipo_atendimento: 'AMB', observacoes: [] }] };
  const res = http.post(`${__ENV.HB_URL || 'http://127.0.0.1:8000'}/api/v1/ingest/erp_a`,
    JSON.stringify(record), { headers: { 'Content-Type': 'application/json',
      'Authorization': `Bearer ${__ENV.HB_API_KEY || 'demo-ingest-key'}`,
      'Idempotency-Key': `k6-${n}-test` } });
  check(res, { 'accepted': r => r.status === 200, 'processed': r => r.json('status') === 'completed' });
  sleep(1);
}
