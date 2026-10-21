// k6 load test against the API inside the demo container (CI: `docker run --network container:<demo> grafana/k6`).
//   READ_KEY / WRITE_KEY: the demo business's viewer and owner keys (random per container start).
// Thresholds fail the run: error rate, and p95 latency for dashboard reads and for checkout-event ingestion.
import http from "k6/http";
import { check } from "k6";

const BASE = __ENV.API_URL || "http://127.0.0.1:8000";
const READ = { headers: { Authorization: `Bearer ${__ENV.READ_KEY}` } };
const WRITE = { headers: { Authorization: `Bearer ${__ENV.WRITE_KEY}`, "Content-Type": "application/json" } };

export const options = {
  scenarios: {
    dashboard: { executor: "ramping-vus", exec: "dashboard", startVUs: 1,
      stages: [{ duration: "20s", target: 15 }, { duration: "40s", target: 15 }, { duration: "10s", target: 0 }] },
    checkout_events: { executor: "constant-arrival-rate", exec: "checkoutEvents", rate: 20, timeUnit: "1s",
      duration: "60s", preAllocatedVUs: 10, maxVUs: 40 },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    "http_req_duration{scenario:dashboard}": ["p(95)<800"],
    "http_req_duration{scenario:checkout_events}": ["p(95)<500"],
    checks: ["rate>0.99"],
  },
};

export function dashboard() {
  for (const path of ["/v1/overview", "/v1/checkout-recovery", "/v1/customers?limit=25", "/v1/debits?limit=25"]) {
    const r = http.get(`${BASE}${path}`, { ...READ, tags: { name: path.split("?")[0] } });
    check(r, { "read 200": (x) => x.status === 200 });
  }
}

export function checkoutEvents() {
  const id = `${__VU}-${__ITER}-${Date.now()}`;
  const body = JSON.stringify({
    event_id: `load-${id}`, type: "initiated", checkout_ref: `LOAD-${id}`, amount_rupees: "499",
    items: [{ name: "Load test item", qty: 1 }],
  });
  const r = http.post(`${BASE}/v1/checkout/events`, body, { ...WRITE, tags: { name: "/v1/checkout/events" } });
  check(r, { "event accepted": (x) => x.status === 200 });
  // the same event again must be a no-op (idempotency under load)
  const again = http.post(`${BASE}/v1/checkout/events`, body, { ...WRITE, tags: { name: "/v1/checkout/events (replay)" } });
  check(again, { "replay is a duplicate": (x) => x.status === 200 && x.json("duplicate") === true });
}
