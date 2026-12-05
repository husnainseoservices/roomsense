"""Stores a reading and applies rules and MPC to its room."""
import json
import pathlib
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models
from .database import settings
from .logic import mpc, rooms, rules, schedule, twin

ALERT_COOLDOWN = timedelta(minutes=10)
AC_MIN_SWITCH = timedelta(minutes=5)  # protects the compressor
FRESH = timedelta(seconds=30)
BLOCK_MIN = 5
DEVICE_DEFAULTS = [("Main Light", "light"), ("Room Fan", "fan"), ("Air Conditioner", "ac")]


def ensure_room(db: Session, room: str):
    for name, kind in DEVICE_DEFAULTS:
        if get_device(db, kind, room) is None:
            # device names are unique in existing databases, so other rooms get a suffix
            full = name if room == settings.default_room else f"{name} ({room})"
            db.add(models.Device(room_id=room, name=full, device_type=kind, is_on=False, mode="manual"))
            db.flush()


def get_device(db: Session, kind: str, room: str):
    return db.scalar(select(models.Device).where(models.Device.device_type == kind, models.Device.room_id == room)
                     .order_by(models.Device.id))


def room_params(room: str):
    """Calibrated values from calibrate.py if present, else assumed defaults."""
    values = {"volume_m3": settings.room_volume_m3}
    path = pathlib.Path(f"room_params_{room}.json")  # room names are validated by the API
    calibrated = path.is_file()
    if calibrated:
        data = json.loads(path.read_text())
        values.update({k: data[k] for k in ("tau_h", "q_person", "q_ac")})
    return twin.RoomParams(**values), calibrated


def _apply(db: Session, device, new_state: bool, reason: str):
    if new_state == device.is_on:
        return
    device.is_on = new_state
    db.add(models.AutomationEvent(room_id=device.room_id, device_id=device.id, device_name=device.name,
                                  action="turned_on" if new_state else "turned_off", reason=reason))


def add_alert(db: Session, room: str, category: str, severity: str, message: str):
    recent = db.scalar(select(models.Alert).where(
        models.Alert.room_id == room, models.Alert.category == category, models.Alert.severity == severity,
        models.Alert.created_at >= datetime.now(timezone.utc) - ALERT_COOLDOWN).limit(1))
    if recent is None:
        db.add(models.Alert(room_id=room, category=category, severity=severity, message=message))
        db.flush()


def room_state(db: Session, room: str, now):
    rows = db.scalars(select(models.SensorReading).where(
        models.SensorReading.room_id == room, models.SensorReading.recorded_at >= now - FRESH)
        .order_by(models.SensorReading.recorded_at.desc()).limit(500))
    latest = {}
    for r in rows:
        latest.setdefault(r.node_id, r)
    keys = ("temperature_c", "humidity_pct", "co2_ppm", "co_ppm", "motion_detected", "smoke_detected")
    return rooms.combine([{k: getattr(r, k) for k in keys} for r in latest.values()])


def _last_motion(db: Session, room: str):
    return db.scalar(select(models.SensorReading.recorded_at).where(
        models.SensorReading.room_id == room, models.SensorReading.motion_detected.is_(True))
        .order_by(models.SensorReading.recorded_at.desc()).limit(1))


def outage_plan(db: Session, room: str, now):
    best = None
    for s in db.scalars(select(models.PowerSchedule).where(
            models.PowerSchedule.room_id == room, models.PowerSchedule.enabled.is_(True))):
        window = schedule.current_or_next_window(
            s.outage_start, s.outage_end, s.recurrence, s.weekdays or [], now, settings.utc_offset_hours)
        if window and (best is None or window[0] < best["start"]):
            best = {"title": s.title, "start": window[0], "end": window[1], "target_c": s.target_temperature_c}
    return best


def mpc_plan(db: Session, room: str, temperature_c, ac_on: bool, now):
    """Solve over the next 3 hours. Returns the MPC result plus the outage used."""
    if temperature_c is None:
        return None
    outage = outage_plan(db, room, now)
    last = _last_motion(db, room)
    occupied = last is not None and now - last < timedelta(minutes=15)
    times = [now + timedelta(minutes=BLOCK_MIN * i) for i in range(36)]
    blocked = [bool(outage and outage["start"] <= t < outage["end"]) for t in times]
    # Comfort counts only while people have recently been present.
    needed = [occupied] * len(times)
    target_at = None
    if outage and outage["start"] > now:
        k = round((outage["start"] - now).total_seconds() / 60 / BLOCK_MIN)
        if 1 <= k <= len(times):
            target_at = k
    params, calibrated = room_params(room)
    result = mpc.solve(temperature_c, ac_on, outage=blocked, comfort_max=settings.comfort_max_c,
                       comfort_needed=needed, target_at=target_at,
                       target_c=outage["target_c"] if outage else None,
                       outdoor_c=settings.outdoor_temp_c,
                       occupants=settings.assumed_occupants if occupied else 0, block_min=BLOCK_MIN, p=params)
    return {**result, "block_min": BLOCK_MIN, "outage": outage, "occupied": occupied, "calibrated": calibrated}


def ingest(db: Session, payload):
    """Used by both HTTP and MQTT."""
    room = payload.room_id
    ensure_room(db, room)
    ac = get_device(db, "ac", room)
    reading = models.SensorReading(**payload.model_dump(), ac_on=ac.is_on)
    db.add(reading)
    db.flush()
    process_room(db, room)
    db.commit()
    db.refresh(reading)
    return reading


def process_room(db: Session, room: str):
    now = datetime.now(timezone.utc)
    state = room_state(db, room, now)

    for category, severity, message in rules.evaluate_alerts(
            state["temperature_c"], state["humidity_pct"], state["co2_ppm"],
            state["co_ppm"], state["smoke_detected"]):
        add_alert(db, room, category, severity, message)

    fan = get_device(db, "fan", room)
    if fan.mode == "auto":
        _apply(db, fan, *rules.fan_decision(fan.is_on, state["temperature_c"], state["co2_ppm"]))

    light = get_device(db, "light", room)
    if light.mode == "auto":
        _apply(db, light, *rules.light_decision(light.is_on, state["motion_detected"], now, _last_motion(db, room)))

    ac = get_device(db, "ac", room)
    if ac.mode == "auto":
        plan = mpc_plan(db, room, state["temperature_c"], ac.is_on, now)
        if plan is None or plan["on"] == ac.is_on:
            return
        outage = plan["outage"]
        in_outage = bool(outage and outage["start"] <= now < outage["end"])
        last_change = db.scalar(select(models.AutomationEvent.created_at)
                                .where(models.AutomationEvent.device_id == ac.id)
                                .order_by(models.AutomationEvent.created_at.desc()).limit(1))
        if not in_outage and last_change and now - last_change < AC_MIN_SWITCH:
            return
        reason = "Outage in progress." if in_outage else (
            "MPC: cooling now gives the lowest predicted cost." if plan["on"]
            else "MPC: cooling is not needed now.")
        _apply(db, ac, plan["on"], reason)
