"""
Sensor calculations — a Python port of the formulas in AQI_Monitoring.ino.

The ESP32 sends only the ADC *pin* voltages (in millivolts, already averaged
and smoothed on the device). Everything else is derived here, so that if a
calibration constant or electrical assumption changes, old raw readings can
be recomputed.

All derived values are experimental estimates:
  * PM2.5 Estimate  -> optical dust proxy from GP2Y10, not size-selective PM2.5
  * SRI values      -> relative sensor response vs. a room-air baseline (0-100)
  * AQI estimate    -> custom CPCB-inspired 0-500 score, not an official AQI
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict

# ADC pins above this are treated as saturated (ESP32, 11 dB attenuation).
ADC_SATURATION_MV = 3100.0
ADC_MIN_VALID_MV = 1.0


@dataclass(frozen=True)
class Calibration:
    """Reference values + electrical assumptions. Mirrors the sketch constants."""

    version: int = 1
    vc: float = 5.0                      # assumed MQ module supply (V)
    dust_ratio: float = 2.0              # 10k + 10k divider
    mq135_ratio: float = 2.0             # 10k + 10k divider
    mq7_ratio: float = 2.0               # 20k + 20k divider
    mq135_rl_eff_kohm: float = 10.0      # 20k module RL (assumed) || 20k divider
    mq7_rl_eff_kohm: float = 8.0         # 10k module RL (assumed) || 40k divider
    dust_vref: float = 0.5478
    mq135_vref: float = 3.8502
    mq135_rs_ref_kohm: float = 2.9863
    mq7_vref: float = 3.6443
    mq7_rs_ref_kohm: float = 2.9759
    dust_sensitivity_v_per_ug: float = 0.005   # 0.5 V per 0.1 mg/m3 (typical)
    gas_sri_aqi_scale: float = 5.0             # arbitrary SRI -> score scaling

    def as_dict(self) -> dict:
        return asdict(self)


# v1: baselines measured 17 Nov 2026 (100 sets x 20 samples per sensor).
CALIBRATION_V1 = Calibration(version=1)

# v2: MQ baselines re-measured 28 Nov 2026 (user-supplied; dust baseline unchanged).
# Rs refs are consistent with the Vrefs under the same RL_eff assumptions.
CALIBRATION_V2 = Calibration(
    version=2,
    dust_vref=0.5478,
    mq135_vref=3.6813,
    mq135_rs_ref_kohm=3.5822,
    mq7_vref=3.2245,
    mq7_rs_ref_kohm=4.4050,
)

# v3: MQ baseline voltages re-measured 28 Nov 2026 (user-supplied; dust unchanged).
# Rs refs derived from the Vrefs: Rs = RL_eff * (Vc / Vref - 1).
CALIBRATION_V3 = Calibration(
    version=3,
    dust_vref=0.5478,
    mq135_vref=3.520,
    mq135_rs_ref_kohm=round(10.0 * (5.0 / 3.520 - 1.0), 4),   # 4.2045
    mq7_vref=2.233,
    mq7_rs_ref_kohm=round(8.0 * (5.0 / 2.233 - 1.0), 4),      # 9.9131
)

# v4: dust 0.225 V, MQ-135 1.415 V and MQ-7 1.155 V set on 2 Dec 2026 (user-supplied).
CALIBRATION_V4 = Calibration(
    version=4,
    dust_vref=0.225,    # user-set dust baseline (changed in place, 2 Dec 2026)
    mq135_vref=1.415,   # user-set MQ-135 baseline (changed in place, 2 Dec 2026)
    mq135_rs_ref_kohm=round(10.0 * (5.0 / 1.415 - 1.0), 4),   # 25.3357
    mq7_vref=1.155,     # user-set MQ-7 baseline (changed in place, 2 Dec 2026)
    mq7_rs_ref_kohm=round(8.0 * (5.0 / 1.155 - 1.0), 4),      # 26.6320
)

# Never edit a published version; add a new one so stored readings keep their meaning.
CALIBRATIONS: dict[int, Calibration] = {
    c.version: c for c in (CALIBRATION_V1, CALIBRATION_V2, CALIBRATION_V3, CALIBRATION_V4)
}

# Applied to every new reading.
CURRENT_CALIBRATION = CALIBRATION_V4

# PM sub-index breakpoints (ug/m3 -> index). Up to 250 follows CPCB PM2.5 bands
# as continuous interpolation; 380 -> 500 is a custom extension (not official).
PM_BREAKPOINTS: list[tuple[float, float]] = [
    (0.0, 0.0),
    (30.0, 50.0),
    (60.0, 100.0),
    (90.0, 200.0),
    (120.0, 300.0),
    (250.0, 400.0),
    (380.0, 500.0),
]

AQI_CATEGORIES: list[tuple[float, str]] = [
    (50, "Good"),
    (100, "Satisfactory"),
    (200, "Moderate"),
    (300, "Poor"),
    (400, "Very Poor"),
    (500, "Severe"),
]


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def pct_change(current: float | None, reference: float) -> float | None:
    if current is None or reference == 0:
        return None
    return (current - reference) / reference * 100.0


def adc_valid(mv: float) -> bool:
    return math.isfinite(mv) and ADC_MIN_VALID_MV <= mv < ADC_SATURATION_MV


def calculate_rs(sensor_v: float, rl_eff_kohm: float, vc: float) -> float | None:
    """Rs = RL_eff * (Vc / Vout - 1). None if outside the physically valid range."""
    if not math.isfinite(sensor_v) or sensor_v <= 0.0 or sensor_v >= vc:
        return None
    return rl_eff_kohm * (vc / sensor_v - 1.0)


def calculate_sri(rs: float | None, rs_ref: float) -> float | None:
    """SRI = clamp(100 * (1 - Rs/Rs_ref), 0, 100). A *rise* in Rs clamps to 0."""
    if rs is None or rs_ref <= 0:
        return None
    return clamp(100.0 * (1.0 - rs / rs_ref), 0.0, 100.0)


def estimate_pm(dust_v: float, cal: Calibration) -> float:
    return max(0.0, (dust_v - cal.dust_vref) / cal.dust_sensitivity_v_per_ug)


def pm_subindex(pm: float) -> float:
    if pm <= 0:
        return 0.0
    for (c_lo, i_lo), (c_hi, i_hi) in zip(PM_BREAKPOINTS, PM_BREAKPOINTS[1:]):
        if pm <= c_hi:
            return i_lo + (i_hi - i_lo) * (pm - c_lo) / (c_hi - c_lo)
    return 500.0


def aqi_category(score: float) -> str:
    for upper, name in AQI_CATEGORIES:
        if score <= upper:
            return name
    return "Severe"


def _mq_block(adc_mv: float, ratio: float, vref: float, rl_eff: float,
              rs_ref: float, vc: float) -> dict:
    adc_v = adc_mv / 1000.0
    sensor_v = adc_v * ratio
    valid = adc_valid(adc_mv)
    rs = calculate_rs(sensor_v, rl_eff, vc) if valid else None
    return {
        "valid": valid and rs is not None,
        "adc_v": adc_v,
        "sensor_v": sensor_v,
        "baseline_v": vref,
        "delta_v": sensor_v - vref,
        "delta_pct": pct_change(sensor_v, vref),
        "rs_kohm": rs,
        "rs_ref_kohm": rs_ref,
        "rs_delta_pct": pct_change(rs, rs_ref),
        "sri": calculate_sri(rs, rs_ref),
    }


def compute(dust_adc_mv: float, mq135_adc_mv: float, mq7_adc_mv: float,
            cal: Calibration = CURRENT_CALIBRATION) -> dict:
    """Compute every derived value for one reading."""
    # --- GP2Y10 ---
    dust_adc_v = dust_adc_mv / 1000.0
    dust_v = dust_adc_v * cal.dust_ratio
    dust_valid = adc_valid(dust_adc_mv)
    pm = estimate_pm(dust_v, cal) if dust_valid else None
    pm_idx = pm_subindex(pm) if pm is not None else None
    dust = {
        "valid": dust_valid,
        "adc_v": dust_adc_v,
        "sensor_v": dust_v,
        "baseline_v": cal.dust_vref,
        "delta_v": dust_v - cal.dust_vref,
        "delta_pct": pct_change(dust_v, cal.dust_vref),
        "pm_ug_m3": pm,
        "pm_subindex": pm_idx,
    }

    mq135 = _mq_block(mq135_adc_mv, cal.mq135_ratio, cal.mq135_vref,
                      cal.mq135_rl_eff_kohm, cal.mq135_rs_ref_kohm, cal.vc)
    mq7 = _mq_block(mq7_adc_mv, cal.mq7_ratio, cal.mq7_vref,
                    cal.mq7_rl_eff_kohm, cal.mq7_rs_ref_kohm, cal.vc)

    # --- Combined score: max of available sub-indices (CPCB structure) ---
    candidates = {
        "pm": pm_idx,
        "smoke_gas": None if mq135["sri"] is None else cal.gas_sri_aqi_scale * mq135["sri"],
        "co_sensitive": None if mq7["sri"] is None else cal.gas_sri_aqi_scale * mq7["sri"],
    }
    available = {k: v for k, v in candidates.items() if v is not None}
    if available:
        driver = max(available, key=available.get)
        aqi = clamp(available[driver], 0.0, 500.0)
    else:
        driver, aqi = None, None

    return {
        "aqi_estimate": aqi,
        "aqi_category": aqi_category(aqi) if aqi is not None else None,
        "aqi_driver": driver,
        "pm25_estimate": pm,
        "smoke_gas_sri": mq135["sri"],
        "co_sensitive_sri": mq7["sri"],
        "sensors": {"gp2y10": dust, "mq135": mq135, "mq7": mq7},
    }
