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

All formulas live in [backend/app/calculations.py](backend/app/calculations.py) and mirror
`AQI_Monitoring.ino`. Calibration constants are in the `Calibration` dataclass there; when you
re-calibrate, add a new version rather than editing v1, so older readings keep their meaning.

The four headline outputs (fixed names and order):

1. **CPCB-Based AQI Estimate** — custom CPCB-inspired 0–500 score, not an official AQI
2. **PM2.5 Estimate** — GP2Y10 optical dust proxy, µg/m³
3. **Smoke & Gas SRI** — MQ-135 relative response, 0–100
4. **CO-Sensitive SRI** — MQ-7 relative response, 0–100 (not CO ppm, not an alarm)

## Deploying (free tiers — check current limits when you deploy)

- **Database:** Supabase → copy the *transaction pooler* connection string into `DATABASE_URL`
  with the prefix `postgresql+psycopg://`. Tables are created automatically on first start.
- **Backend:** any Python host that runs `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  (e.g. Render, Railway, Fly.io). Set `DATABASE_URL`, `DEVICE_API_KEY`, `CORS_ORIGINS`
  (your Vercel URL). Free tiers that sleep will drop the first upload after idling.
- **Frontend:** Vercel → root directory `frontend`, framework Vite, env `VITE_API_URL`.

See [esp32_upload_snippet.md](esp32_upload_snippet.md) for the device side.
