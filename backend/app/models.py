from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Index
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Reading(Base):
    """One upload from the ESP32: raw ADC voltages plus the values derived from them."""

    __tablename__ = "readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    device_id: Mapped[str] = mapped_column(String(64), index=True)
    sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    samples_valid: Mapped[bool] = mapped_column(Boolean, default=True)
    calibration_version: Mapped[int] = mapped_column(Integer)

    # Raw measurements (ADC pin millivolts, as sent by the ESP32)
    dust_adc_mv: Mapped[float] = mapped_column(Float)
    mq135_adc_mv: Mapped[float] = mapped_column(Float)
    mq7_adc_mv: Mapped[float] = mapped_column(Float)

    # Headline derived values (columns, so history queries stay cheap)
    aqi_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm25_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    smoke_gas_sri: Mapped[float | None] = mapped_column(Float, nullable=True)
    co_sensitive_sri: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Full diagnostics block (voltages, Rs, % changes) for each sensor
    derived: Mapped[dict] = mapped_column(JSON)

    __table_args__ = (Index("ix_readings_device_time", "device_id", "received_at"),)
