"""
Posts SIMULATED readings to the API so the dashboard can be developed and
demoed without the ESP32. Every reading is flagged simulated=true and uses
device_id "simulator", and the dashboard labels it as such.

Values wander around the real calibration baselines, with an occasional
short "event" (dust puff or gas response) so the charts have something to show.

Usage:
    python simulate.py                       # one reading every 5 s
    python simulate.py --interval 2 --url http://localhost:8000 --key change-me
    python simulate.py --backfill 120        # first insert 120 back-to-back readings
"""

import argparse
import json
import math
import random
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from app.calculations import CURRENT_CALIBRATION as CAL


def mv_for_rs(rs: float, rl_eff: float, ratio: float) -> float:
    """Invert Rs = RL*(Vc/V - 1) to get the ADC pin mV for a target Rs."""
    v = CAL.vc * rl_eff / (rl_eff + rs)
    return v / ratio * 1000.0


class Sim:
    def __init__(self) -> None:
        self.t = 0
        self.event_left = 0
        self.event_kind = None

    def step(self) -> dict:
        self.t += 1
        drift = math.sin(self.t / 40.0)

        if self.event_left == 0 and random.random() < 0.02:
            self.event_kind = random.choice(["dust", "gas"])
            self.event_left = random.randint(8, 20)

        dust_extra_v = 0.0
        gas_drop = 0.0
        if self.event_left > 0:
            peak = math.sin(math.pi * self.event_left / 20.0)
            if self.event_kind == "dust":
                dust_extra_v = 0.15 * peak
            else:
                gas_drop = 0.35 * peak
            self.event_left -= 1

        dust_v = CAL.dust_vref + 0.03 + 0.015 * drift + dust_extra_v + random.gauss(0, 0.004)
        rs135 = CAL.mq135_rs_ref_kohm * (1.0 + 0.05 * drift - gas_drop + random.gauss(0, 0.01))
        rs7 = CAL.mq7_rs_ref_kohm * (1.0 + 0.04 * drift - 0.6 * gas_drop + random.gauss(0, 0.01))

        return {
            "device_id": "simulator",
            "sequence": self.t,
            "simulated": True,
            "dust_adc_mv": round(dust_v / CAL.dust_ratio * 1000, 1),
            "mq135_adc_mv": round(mv_for_rs(rs135, CAL.mq135_rl_eff_kohm, CAL.mq135_ratio), 1),
            "mq7_adc_mv": round(mv_for_rs(rs7, CAL.mq7_rl_eff_kohm, CAL.mq7_ratio), 1),
            "samples_valid": True,
            "calibration_version": CAL.version,
        }


def post(url: str, key: str, payload: dict) -> dict:
    req = urllib.request.Request(
        f"{url}/api/readings",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Device-Key": key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.loads(res.read())


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--key", default="change-me")
    p.add_argument("--interval", type=float, default=5.0)
    p.add_argument("--backfill", type=int, default=0)
    args = p.parse_args()

    sim = Sim()
    start = datetime.now(timezone.utc) - timedelta(seconds=args.backfill * args.interval)
    for i in range(args.backfill):
        payload = sim.step()
        payload["measured_at"] = (start + timedelta(seconds=i * args.interval)).isoformat()
        post(args.url, args.key, payload)
    if args.backfill:
        print(f"backfilled {args.backfill} readings")

    while True:
        out = post(args.url, args.key, sim.step())
        print(f"seq={out['sequence']:>5}  AQI={out['aqi_estimate']:6.1f}  "
              f"PM={out['pm25_estimate']:6.2f}  SRI135={out['smoke_gas_sri']:5.1f}  "
              f"SRI7={out['co_sensitive_sri']:5.1f}")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
