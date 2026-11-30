from datetime import datetime

from pydantic import BaseModel, Field


class ReadingIn(BaseModel):
    """Payload the ESP32 POSTs to /api/readings."""

    device_id: str = Field(min_length=1, max_length=64, examples=["esp32_air_01"])
    sequence: int | None = Field(default=None, ge=0)
    dust_adc_mv: float = Field(ge=0, le=4000, description="GP2Y10 ADC pin voltage, mV (GPIO34)")
    mq135_adc_mv: float = Field(ge=0, le=4000, description="MQ-135 ADC pin voltage, mV (GPIO35)")
    mq7_adc_mv: float = Field(ge=0, le=4000, description="MQ-7 ADC pin voltage, mV (GPIO32)")
    samples_valid: bool = True
    calibration_version: int | None = Field(
        default=None,
        description="Accepted for compatibility but ignored: the backend applies its current calibration.",
    )
    simulated: bool = False
    measured_at: datetime | None = Field(
        default=None,
        description="Optional measurement time (UTC). Omit to use the server's receive time. "
                    "Lets a device upload readings it buffered while offline.",
    )


class ReadingOut(BaseModel):
    id: int
    received_at: datetime
    device_id: str
    sequence: int | None
    simulated: bool
    samples_valid: bool
    calibration_version: int
    dust_adc_mv: float
    mq135_adc_mv: float
    mq7_adc_mv: float
    aqi_estimate: float | None
    aqi_category: str | None
    aqi_driver: str | None
    pm25_estimate: float | None
    smoke_gas_sri: float | None
    co_sensitive_sri: float | None
    sensors: dict


class HistoryPoint(BaseModel):
    t: datetime
    aqi_estimate: float | None
    pm25_estimate: float | None
    smoke_gas_sri: float | None
    co_sensitive_sri: float | None
    dust_v: float | None
    mq135_v: float | None
    mq7_v: float | None
    mq135_rs_delta_pct: float | None
    mq7_rs_delta_pct: float | None


class DeviceStatus(BaseModel):
    device_id: str
    last_seen: datetime | None
    seconds_since: float | None
    online: bool
    simulated: bool
    total_readings: int
