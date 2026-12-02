# BreathBoard

A low-cost ESP32 air-quality monitor with a live web dashboard (GP2Y10 · MQ-135 · MQ-7).

```
ESP32 (GP2Y10, MQ-135, MQ-7)
   │  HTTPS POST /api/readings   {dust_adc_mv, mq135_adc_mv, mq7_adc_mv}
   ▼
FastAPI backend  ── computes every derived value ──▶  PostgreSQL (Supabase) / SQLite locally
   ▲
   │  GET /api/readings/latest, /history, /devices, /calibration   (polled every 5 s)
React dashboard (Vite + Tailwind + Recharts)
```

The ESP32 only sends the three **ADC pin voltages** (averaged/smoothed on the device).
The backend stores those raw values *and* the derived ones, so readings can be recomputed
if a calibration constant or electrical assumption changes later.

## Run locally

**Backend** (Python 3.11+)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # fish: source .venv/bin/activate.fish
pip install -r requirements.txt
cp .env.example .env                                    # edit DEVICE_API_KEY
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

**Simulated data** (no hardware needed — readings are flagged `simulated` and labelled on the site)

```bash
cd backend && python simulate.py --backfill 120 --interval 3 --key <DEVICE_API_KEY>
```

**Frontend** (Node 20+)

```bash
cd frontend
npm install
cp .env.example .env          # VITE_API_URL=http://localhost:8000
npm run dev                   # http://localhost:5173
```

**Tests**

```bash
cd backend && pytest          # includes a check against the real 17 Nov ESP32 Serial output
```

## API

| Method | Path | Notes |
|---|---|---|
| POST | `/api/readings` | Device upload. Header `X-Device-Key` required. |
| GET | `/api/readings/latest?device_id=` | Latest reading + full diagnostics |
| GET | `/api/readings/history?minutes=60&device_id=` | Downsampled time series |
| GET | `/api/devices` | Last-seen / online status per device |
| GET | `/api/calibration` | Constants, breakpoints, limitations |
| GET | `/api/health` | Liveness |

Upload payload:

```json
{
  "device_id": "esp32_air_01",
  "sequence": 1042,
  "dust_adc_mv": 298.6,
  "mq135_adc_mv": 1815.2,
  "mq7_adc_mv": 1685.5,
  "samples_valid": true,
  "calibration_version": 1
}
```

## Where the numbers come from

All formulas live in [backend/app/calculations.py](backend/app/calculations.py). Calibration
constants are versioned `Calibration` profiles (v1–v4); new readings always use
`CURRENT_CALIBRATION`, whatever `calibration_version` the device sends, and each stored row
records the version that was applied. Because raw millivolts are stored, readings can be
recomputed if a profile is corrected.

Active profile (**v4**):

| Sensor | Baseline voltage (Vref) | Reference Rs | RL_eff | Divider |
|---|---|---|---|---|
| GP2Y10 dust | 0.225 V | — | — | ×2 |
| MQ-135 | 2.470 V | 10.2429 kΩ | 10 kΩ | ×2 |
| MQ-7 | 1.841 V | 13.7273 kΩ | 8 kΩ | ×2 |

How a reading is calculated (sensor voltage = ADC pin voltage × 2, Vc = 5 V):

- **PM2.5** = max(0, (V_dust − 0.225) / 0.005) µg/m³, then mapped to the CPCB PM sub-index
  (0→0, 30→50, 60→100, 90→200, 120→300, 250→400, 380→500)
- **Rs** = RL_eff × (5 / V_sensor − 1); **SRI** = clamp(100 × (1 − Rs / Rs_ref), 0, 100)
- **AQI estimate** = clamp(max(PM sub-index, 5 × SRI_MQ135, 5 × SRI_MQ7), 0, 500)

To recalibrate, add a new `Calibration(version=N, …)`, register it in `CALIBRATIONS`, point
`CURRENT_CALIBRATION` at it and add it to the tests.

The four headline outputs (fixed names and order):

1. **CPCB-Based AQI Estimate** — custom CPCB-inspired 0–500 score, not an official AQI
2. **PM2.5 Estimate** — GP2Y10 optical dust proxy, µg/m³
3. **Smoke & Gas SRI** — MQ-135 relative response, 0–100
4. **CO-Sensitive SRI** — MQ-7 relative response, 0–100 (not CO ppm, not an alarm)

## Deployment (live)

| Part | Where | Notes |
|---|---|---|
| Database | Supabase Postgres (Mumbai) | Transaction pooler, port 6543. Tables are created on first start |
| Backend | Render free web service (Singapore), `https://breathboard-api.onrender.com` | Defined in [render.yaml](render.yaml); redeploys on every push to `main` |
| Frontend | Vercel, root directory `frontend` | Env `VITE_API_URL=https://breathboard-api.onrender.com` |

Render environment variables (set in the Render dashboard, never committed):
`DATABASE_URL` (`postgresql+psycopg://…pooler.supabase.com:6543/postgres`), `DEVICE_API_KEY`,
`CORS_ORIGINS` (comma-separated, e.g. `https://<your-app>.vercel.app,http://localhost:5173`).

The free Render instance sleeps after ~15 min without requests; the first request afterwards takes
~50 s. Before a demo, open `/api/health` once or switch the device on a few minutes early.
