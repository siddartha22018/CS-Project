# NetGuard: Cloud-Based Network Traffic Monitoring & Security Dashboard

Flask + Scapy/Psutil + Isolation Forest + Bootstrap 5 / Chart.js. It monitors **your own machine's** network
traffic (metadata only), detects suspicious patterns with a rule engine and a machine-learning model, and shows
everything on a dark, responsive dashboard.

## Two modes (important)

| | Local Monitoring Mode | Cloud Dashboard Demo Mode |
|---|---|---|
| Data | Real header metadata of *this* computer's traffic (Scapy) + psutil stats | Simulated traffic and attacks (RFC 5737 documentation IPs) |
| Needs | `sudo`/Administrator (+ Npcap on Windows) | Nothing |
| Labelled | "Live data" badge | "Simulated data" badge |
| Where | Run the app locally: `python run.py --live` | Default; used on Render/AWS |

A cloud server can only see **its own** traffic. It cannot monitor your home, campus or office network unless an
authorized agent or network telemetry (NetFlow/sflow/mirror port) sends data to it. That is why cloud deployments
default to Demo Mode. Every traffic/alert/device row has a `data_source` column (`demo` or `live`) so simulated and
real data never mix, and the UI filters by the active mode.

**Privacy / ethics:** only headers are read (IPs, ports, protocol, size, TCP flags, time). Payloads, passwords and
tokens are never touched. Promiscuous mode is off and packets that are not to/from this host are discarded.
The detectors only *report*; nothing here attacks, scans or blocks. Monitor only networks you are authorized to monitor.

## Quick start

```bash
cd network-security-dashboard
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                      # Demo mode -> http://127.0.0.1:5000
```
1. Open the page and **Register**. The first account becomes the *admin* (can start/stop monitoring, generate scenarios, delete alerts). Later accounts are *viewers*.
2. The dashboard fills immediately (7 days of simulated history is seeded) and refreshes every 4 s.
3. Go to **Threat Detection** and click *Port scan*, *DoS-like spike*, etc. to watch detections appear under **Security Alerts**.

Live capture of your own traffic:
```bash
sudo .venv/bin/python run.py --live        # Linux/macOS
# Windows: install Npcap, open an Administrator terminal, then: python run.py --live
```
If capture is not permitted the app says why and **falls back to demo mode** instead of crashing.
The Connections table needs elevated rights on some OSes (macOS); otherwise it shows what your user can see.

## Configuration (environment variables / `.env`)
See `.env.example`. Key ones: `APP_ENV` (development|production|testing), `SECRET_KEY` (required in production),
`DATABASE_URL` (default SQLite in `instance/`), `MONITOR_MODE`, `ALLOW_LIVE_CAPTURE`, `MONITOR_INTERFACE`,
`TICK_SECONDS`, `DEMO_ATTACK_PROBABILITY`, `MAX_TRAFFIC_ROWS`, `RETENTION_DAYS`.

## Project layout
```
app.py  config.py  run.py  Procfile  render.yaml  requirements.txt
database/    models.py (Users, NetworkTraffic, SecurityAlerts, NetworkDevices) · queries.py · seed.py
monitoring/  packet_monitor.py (Scapy capture + demo generator) · connection_monitor.py (psutil)
             traffic_analyzer.py (features, timelines) · service.py (background loop, persistence, detection)
detection/   rule_engine.py · anomaly_detection.py (Isolation Forest) · train_model.py
routes/      auth · dashboard (pages + stats) · monitoring · alerts · analytics
templates/   base, login, register, dashboard, monitoring, traffic, threats, alerts, devices, analytics, settings, error
static/      css/style.css · js/{charts,dashboard,monitoring,alerts}.js
ml_models/   saved model + metrics.json        tests/   detection + API tests
```
(Additions beyond the brief: `monitoring/service.py`, `database/queries.py`, `database/seed.py`, `templates/threats.html`, `error.html`, a `role` column on users, and a `data_source` column on data tables.)

## Detection
**Rule engine** (`detection/rule_engine.py`, thresholds in `Thresholds`): port scan, high connection frequency, repeated
connection attempts (SYN), traffic spike vs rolling baseline, sensitive-port activity, unexpected protocol mix (ICMP/UDP share),
abnormal inbound/outbound byte balance. Each alert stores event ID, timestamp, source/destination IP, protocol, type,
severity (Critical/High/Medium/Low), description, detection method, status.

**Isolation Forest** (`detection/`): per source IP in each 3 s window it computes avg packet size, packet frequency,
connection frequency, protocol type, incoming volume, outgoing volume, connection duration (log-scaled + standardised), then labels
*Normal Traffic* / *Anomalous Traffic*. Train/evaluate/save with `python -m detection.train_model` (also auto-runs on first start if no model file exists).
It is trained unsupervised on **simulated normal** traffic; the simulator's labels are used only for evaluation.
Latest run on simulated data: precision ≈ 0.98, recall ≈ 0.86, false-positive rate ≈ 0.7 %.
Honest limitation: the model catches port scans, floods, brute-force bursts and ICMP floods (100 %) but **misses the
data-exfiltration scenario (0 %)**; the rule engine's in/out-balance rule catches that one. The two detectors complement each other.
Scores on simulated data say little about real networks: retrain on your own captured traffic for real use.

Prediction API example (logged in; send the `X-CSRF-Token` header from the page's `<meta name="csrf-token">`):
```json
POST /api/ml/predict
{"avg_packet_size":50,"packet_frequency":30,"connection_frequency":70,"protocol_type":0,
 "incoming_volume":3000,"outgoing_volume":0,"connection_duration":3}
```

## REST API (all JSON: `{"success":true,"data":...}` or `{"success":false,"error":{code,message}}`)
`GET /api/dashboard/stats` · `GET /api/traffic/live` · `GET /api/traffic/history?range=&protocol=&direction=&ip=&page=` ·
`GET /api/connections` · `GET /api/alerts?q=&severity=&status=&date_from=&date_to=&page=` · `GET /api/alerts/stats` ·
`POST /api/alerts/resolve/<id>` · `GET /api/analytics/protocols?range=` · `GET /api/analytics/traffic?range=5m|1h|24h|7d` ·
`GET /api/devices` · `GET /api/monitoring/status` · `POST /api/monitoring/start` · `POST /api/monitoring/stop` ·
`POST /api/demo/generate-traffic` (`{"scenario": "port_scan|dos|suspicious|icmp_flood|data_exfil|normal|mixed"}`).
Extras: `GET/DELETE /api/alerts/<id>`, `DELETE /api/alerts` (simulated alerts only), `GET /api/detection/info`,
`GET /api/ml/info`, `POST /api/ml/predict`, `POST /api/ml/retrain`, `POST /api/auth/change-password`.
Everything except login/register/health requires a session; start/stop, scenario generation, deletes and retraining need the admin role.
State-changing requests need the CSRF token.

## Testing
```bash
pip install pytest
pytest -q tests/test_detection.py            # rules, ML, analytics (no DB needed)
APP_ENV=testing pytest -q tests/test_api.py  # auth, CSRF, RBAC, endpoints, demo flow (needs all requirements)
```
Manual check: register → Threat Detection → run *Port scan* → Security Alerts shows a High "Port Scan Detected" alert → resolve it → dashboard counters change.

## Cloud deployment
**Render** (included `render.yaml`): push to GitHub → *New → Blueprint* → pick the repo. It builds with
`pip install -r requirements.txt && python -m detection.train_model` and starts
`gunicorn app:app --workers 1 --threads 4`. Use **one worker**: the monitoring engine is a thread inside the process.
Free-tier disks are ephemeral; for persistent data create a Render PostgreSQL DB and set `DATABASE_URL` (`postgres://` is auto-fixed).
**AWS** (Elastic Beanstalk / EC2 / App Runner): the `Procfile` works as-is for Beanstalk; set `APP_ENV=production`,
`SECRET_KEY`, `ALLOW_LIVE_CAPTURE=false`, optionally `DATABASE_URL` to an RDS PostgreSQL instance. Put it behind HTTPS (session cookies are `Secure` in production).
To monitor a real remote network, run the app on a machine inside that network (with authorization) or add an agent/telemetry feed. That integration is not included.

## Known limitations
- Stored packets are capped per tick and in total (`MAX_*` settings) so a busy link can't fill the database, so historical charts of live data are sampled.
- Login has no rate limiting/lockout; add one (e.g. Flask-Limiter) before exposing it publicly.
- No database migrations (tables auto-created); use Flask-Migrate if you evolve the schema.
