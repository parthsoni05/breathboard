import hmac
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from . import calculations as calc
from .config import settings
from .db import Base, engine, get_session
from .models import Reading
from .schemas import DeviceStatus, HistoryPoint, ReadingIn, ReadingOut

@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="BreathBoard API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ---------- helpers ----------

def _aware(dt: datetime | None) -> datetime | None:
    """SQLite drops tzinfo; treat stored timestamps as UTC."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _to_out(r: Reading) -> ReadingOut:
    d = r.derived
    return ReadingOut(
        id=r.id,
        received_at=_aware(r.received_at),
        device_id=r.device_id,
        sequence=r.sequence,
        simulated=r.simulated,
        samples_valid=r.samples_valid,
        calibration_version=r.calibration_version,
        dust_adc_mv=r.dust_adc_mv,
        mq135_adc_mv=r.mq135_adc_mv,
        mq7_adc_mv=r.mq7_adc_mv,
        aqi_estimate=r.aqi_estimate,
        aqi_category=d.get("aqi_category"),
        aqi_driver=d.get("aqi_driver"),
        pm25_estimate=r.pm25_estimate,
        smoke_gas_sri=r.smoke_gas_sri,
        co_sensitive_sri=r.co_sensitive_sri,
        sensors=d["sensors"],
    )


def _default_device(session: Session) -> str | None:
    """The most recently seen device, preferring real hardware over the simulator."""
    for simulated in (False, True):
        row = session.execute(
            select(Reading.device_id)
            .where(Reading.simulated == simulated)
            .order_by(Reading.received_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if row:
            return row
    return None


def require_device_key(x_device_key: str = Header(default="")) -> None:
    if not hmac.compare_digest(x_device_key, settings.device_api_key):
        raise HTTPException(401, "Invalid or missing X-Device-Key")


# ---------- routes ----------

@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "service": "BreathBoard API",
        "status": "running",
        "docs": "/docs",
        "endpoints": ["/api/health", "/api/readings/latest", "/api/readings/history",
                      "/api/devices", "/api/calibration", "POST /api/readings"],
    }


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/readings", response_model=ReadingOut, status_code=201,
          dependencies=[Depends(require_device_key)])
def create_reading(payload: ReadingIn, session: Session = Depends(get_session)) -> ReadingOut:
    # Calibration constants live on the backend, so the backend picks the version.
    cal = calc.CURRENT_CALIBRATION
    result = calc.compute(payload.dust_adc_mv, payload.mq135_adc_mv, payload.mq7_adc_mv, cal)

    now = datetime.now(timezone.utc)
    timestamp = now
    if payload.measured_at is not None:
        timestamp = _aware(payload.measured_at)
        if timestamp > now + timedelta(minutes=2) or timestamp < now - timedelta(days=7):
            raise HTTPException(422, "measured_at must be within the last 7 days and not in the future")

    reading = Reading(
        received_at=timestamp,
        device_id=payload.device_id,
        sequence=payload.sequence,
        simulated=payload.simulated,
        samples_valid=payload.samples_valid,
        calibration_version=cal.version,
        dust_adc_mv=payload.dust_adc_mv,
        mq135_adc_mv=payload.mq135_adc_mv,
        mq7_adc_mv=payload.mq7_adc_mv,
        aqi_estimate=result["aqi_estimate"],
        pm25_estimate=result["pm25_estimate"],
        smoke_gas_sri=result["smoke_gas_sri"],
        co_sensitive_sri=result["co_sensitive_sri"],
        derived=result,
    )
    session.add(reading)
    session.commit()
    session.refresh(reading)
    return _to_out(reading)


@app.get("/api/readings/latest", response_model=ReadingOut | None)
def latest_reading(device_id: str | None = None,
                   session: Session = Depends(get_session)) -> ReadingOut | None:
    device_id = device_id or _default_device(session)
    if device_id is None:
        return None
    r = session.execute(
        select(Reading).where(Reading.device_id == device_id)
        .order_by(Reading.received_at.desc()).limit(1)
    ).scalar_one_or_none()
    return _to_out(r) if r else None


@app.get("/api/readings/history", response_model=list[HistoryPoint])
def reading_history(
    device_id: str | None = None,
    minutes: int = Query(60, ge=1, le=60 * 24 * 30),
    max_points: int = Query(600, ge=10, le=5000),
    session: Session = Depends(get_session),
) -> list[HistoryPoint]:
    device_id = device_id or _default_device(session)
    if device_id is None:
        return []
    since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    rows = session.execute(
        select(Reading).where(Reading.device_id == device_id, Reading.received_at >= since)
        .order_by(Reading.received_at.asc())
    ).scalars().all()

    # Simple stride downsampling keeps long windows light for the browser.
    stride = max(1, -(-len(rows) // max_points))
    points = []
    for r in rows[::stride]:
        s = r.derived["sensors"]
        points.append(HistoryPoint(
            t=_aware(r.received_at),
            aqi_estimate=r.aqi_estimate,
            pm25_estimate=r.pm25_estimate,
            smoke_gas_sri=r.smoke_gas_sri,
            co_sensitive_sri=r.co_sensitive_sri,
            dust_v=s["gp2y10"]["sensor_v"],
            mq135_v=s["mq135"]["sensor_v"],
            mq7_v=s["mq7"]["sensor_v"],
            mq135_rs_delta_pct=s["mq135"]["rs_delta_pct"],
            mq7_rs_delta_pct=s["mq7"]["rs_delta_pct"],
        ))
    return points


@app.get("/api/devices", response_model=list[DeviceStatus])
def devices(session: Session = Depends(get_session)) -> list[DeviceStatus]:
    rows = session.execute(
        select(Reading.device_id, func.max(Reading.received_at), func.count(Reading.id),
               func.max(cast(Reading.simulated, Integer)))
        .group_by(Reading.device_id)
    ).all()
    now = datetime.now(timezone.utc)
    out = []
    for device_id, last_seen, count, simulated in rows:
        last_seen = _aware(last_seen)
        since = (now - last_seen).total_seconds() if last_seen else None
        out.append(DeviceStatus(
            device_id=device_id,
            last_seen=last_seen,
            seconds_since=since,
            online=since is not None and since <= settings.online_threshold_s,
            simulated=bool(simulated),
            total_readings=count,
        ))
    out.sort(key=lambda d: (d.simulated, -(d.last_seen.timestamp() if d.last_seen else 0)))
    return out


@app.get("/api/calibration")
def calibration() -> dict:
    return {
        **calc.CURRENT_CALIBRATION.as_dict(),
        "available_versions": sorted(calc.CALIBRATIONS),
        "pm_breakpoints": calc.PM_BREAKPOINTS,
        "aqi_categories": calc.AQI_CATEGORIES,
        "online_threshold_s": settings.online_threshold_s,
        "notes": [
            "PM2.5 Estimate is an optical dust proxy (GP2Y10), not a size-selective PM2.5 measurement.",
            "SRI values are relative sensor responses vs. a room-air baseline, not gas concentrations.",
            "MQ-7 runs on a constant 5 V heater; the CO-Sensitive SRI is not a CO alarm.",
            "The AQI estimate is a custom CPCB-inspired score from instantaneous readings, not an official AQI.",
            "Module load resistances are datasheet-recommended assumptions, not measured values.",
        ],
    }
