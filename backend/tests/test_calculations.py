"""
The first test reproduces the real Serial Monitor snapshot recorded on 17 Nov 2026,
so the backend is checked against what the ESP32 sketch actually printed.
"""

import pytest

from app import calculations as calc


def test_matches_recorded_esp32_snapshot():
    # The 17 Nov snapshot was produced with the v1 baselines.
    r = calc.compute(dust_adc_mv=298.6, mq135_adc_mv=1815.2, mq7_adc_mv=1685.5,
                     cal=calc.CALIBRATIONS[1])

    dust = r["sensors"]["gp2y10"]
    assert dust["sensor_v"] == pytest.approx(0.5972, abs=1e-4)
    assert dust["delta_v"] == pytest.approx(0.0494, abs=1e-4)
    assert r["pm25_estimate"] == pytest.approx(9.88, abs=0.01)
    assert round(r["aqi_estimate"]) == 16
    assert r["aqi_driver"] == "pm"
    assert r["aqi_category"] == "Good"

    mq135 = r["sensors"]["mq135"]
    assert mq135["sensor_v"] == pytest.approx(3.6304, abs=1e-3)
    assert mq135["delta_pct"] == pytest.approx(-5.71, abs=0.02)
    assert mq135["rs_kohm"] == pytest.approx(3.772, abs=0.002)
    assert mq135["rs_delta_pct"] == pytest.approx(26.3, abs=0.1)
    assert r["smoke_gas_sri"] == 0.0

    mq7 = r["sensors"]["mq7"]
    assert mq7["sensor_v"] == pytest.approx(3.3710, abs=1e-3)
    assert mq7["rs_kohm"] == pytest.approx(3.866, abs=0.002)
    assert mq7["rs_delta_pct"] == pytest.approx(29.9, abs=0.1)
    assert r["co_sensitive_sri"] == 0.0


def test_baseline_gives_zero_everything():
    cal = calc.CURRENT_CALIBRATION
    r = calc.compute(cal.dust_vref * 500, cal.mq135_vref * 500, cal.mq7_vref * 500)
    assert r["pm25_estimate"] == pytest.approx(0, abs=1e-6)
    assert r["smoke_gas_sri"] == pytest.approx(0, abs=0.01)  # Rs_ref is rounded to 4 dp
    assert r["sensors"]["mq135"]["rs_delta_pct"] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("version,vrefs", [
    (2, (0.5478, 3.6813, 3.2245)),
    (3, (0.5478, 3.520, 2.233)),
    (4, (0.5478, 2.874, 1.841)),
])
def test_calibration_constants_and_consistency(version, vrefs):
    c = calc.CALIBRATIONS[version]
    assert (c.dust_vref, c.mq135_vref, c.mq7_vref) == vrefs
    # Each Rs_ref must equal Rs computed at its own Vref (same RL_eff assumptions).
    assert calc.calculate_rs(c.mq135_vref, c.mq135_rl_eff_kohm, c.vc) == pytest.approx(c.mq135_rs_ref_kohm, abs=1e-3)
    assert calc.calculate_rs(c.mq7_vref, c.mq7_rl_eff_kohm, c.vc) == pytest.approx(c.mq7_rs_ref_kohm, abs=1e-3)


def test_current_calibration_is_latest():
    assert calc.CURRENT_CALIBRATION is calc.CALIBRATIONS[max(calc.CALIBRATIONS)]


def test_gas_response_drives_aqi():
    # Rs falls to half its reference -> SRI 50 -> gas contribution 250.
    cal = calc.CURRENT_CALIBRATION
    rs = cal.mq135_rs_ref_kohm / 2
    v = cal.vc * cal.mq135_rl_eff_kohm / (cal.mq135_rl_eff_kohm + rs)
    r = calc.compute(cal.dust_vref * 500, v * 500, cal.mq7_vref * 500)
    assert r["smoke_gas_sri"] == pytest.approx(50, abs=0.1)
    assert r["aqi_estimate"] == pytest.approx(250, abs=0.5)
    assert r["aqi_driver"] == "smoke_gas"


@pytest.mark.parametrize("pm,expected", [(0, 0), (30, 50), (45, 75), (60, 100),
                                          (90, 200), (250, 400), (380, 500), (1000, 500)])
def test_pm_subindex_breakpoints(pm, expected):
    assert calc.pm_subindex(pm) == pytest.approx(expected)


def test_saturated_adc_is_invalid():
    r = calc.compute(298.6, 3150.0, 1685.5)
    assert r["sensors"]["mq135"]["valid"] is False
    assert r["smoke_gas_sri"] is None
    # AQI still computed from the remaining valid sensors
    assert r["aqi_estimate"] is not None
