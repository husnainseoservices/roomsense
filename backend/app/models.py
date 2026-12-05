from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    room_id: Mapped[str] = mapped_column(String(40), default="lab1", server_default="lab1", index=True)
    node_id: Mapped[str] = mapped_column(String(40), default="node1", server_default="node1")
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    co2_ppm: Mapped[float | None] = mapped_column(Float, nullable=True)
    co_ppm: Mapped[float | None] = mapped_column(Float, nullable=True)
    motion_detected: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    smoke_detected: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ac_on: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )


class Device(Base):
    __tablename__ = "devices"
    room_id: Mapped[str] = mapped_column(String(40), default="lab1", server_default="lab1", index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    device_type: Mapped[str] = mapped_column(String(50))
    is_on: Mapped[bool] = mapped_column(Boolean, default=False)
    mode: Mapped[str] = mapped_column(String(20), default="manual")


class Alert(Base):
    __tablename__ = "alerts"
    room_id: Mapped[str] = mapped_column(String(40), default="lab1", server_default="lab1", index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    category: Mapped[str] = mapped_column(String(50))
    message: Mapped[str] = mapped_column(String(300))
    severity: Mapped[str] = mapped_column(String(20), default="info")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)


class AutomationEvent(Base):
    __tablename__ = "automation_events"
    room_id: Mapped[str] = mapped_column(String(40), default="lab1", server_default="lab1", index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id"), nullable=True)
    device_name: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(30))
    reason: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )


class PowerSchedule(Base):
    __tablename__ = "power_schedules"
    room_id: Mapped[str] = mapped_column(String(40), default="lab1", server_default="lab1", index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(120), default="Electricity outage")
    outage_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    outage_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    target_temperature_c: Mapped[float] = mapped_column(Float, default=25.0)
    precool_minutes: Mapped[int] = mapped_column(Integer, default=30)
    recurrence: Mapped[str] = mapped_column(String(20), default="once")
    weekdays: Mapped[list] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )
