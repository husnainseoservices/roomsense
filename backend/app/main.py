import base64
import binascii
import csv
import io
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import Base, engine, get_db, settings
from . import ai_assistant, automation, models, mqtt_bridge, schemas
from .logic import security, twin
from .migrate import add_missing_columns

limiter = security.Limiter()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.auth_disabled and (len(settings.admin_password) < 8 or len(settings.secret_key) < 32):
        raise RuntimeError("Set ADMIN_PASSWORD (8+ characters) and SECRET_KEY (32+ characters) in .env")
    Base.metadata.create_all(bind=engine)
    add_missing_columns(engine)
    with Session(engine) as db:
        automation.ensure_room(db, settings.default_room)
        db.commit()
    mqtt_bridge.start()
    yield
    mqtt_bridge.stop()


app = FastAPI(title="Smart Room API", version="0.6.0", lifespan=lifespan)

# Requests a node or camera script may make with X-API-Key instead of a login.
NODE_ROUTES = {("POST", "/api/readings"), ("GET", "/api/devices"), ("POST", "/api/events/smoking")}
OPEN_PATHS = {"/api/health", "/api/login"}


@app.middleware("http")
async def require_login(request: Request, call_next):
    path = request.url.path.rstrip("/")
    if (settings.auth_disabled or request.method == "OPTIONS"
            or not path.startswith("/api") or path in OPEN_PATHS):
        return await call_next(request)
    if ((request.method, path) in NODE_ROUTES
            and security.same(request.headers.get("x-api-key"), settings.api_key)):
        return await call_next(request)
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    if security.check_token(settings.secret_key, token):
        return await call_next(request)
    return JSONResponse({"detail": "Login required"}, status_code=401)


# Added after the login middleware so CORS headers are also present on 401 replies.
origins = {settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173"}
app.add_middleware(CORSMiddleware, allow_origins=list(origins), allow_methods=["*"], allow_headers=["*"])


def room_query(room: str | None = Query(default=None, pattern=schemas.ROOM_PATTERN)) -> str:
    return room or settings.default_room


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "smart-room-api"}


@app.post("/api/login")
def login(payload: schemas.LoginIn, request: Request):
    who = request.client.host if request.client else "?"
    if limiter.blocked(who):
        raise HTTPException(status_code=429, detail="Too many attempts. Wait 5 minutes.")
    if not security.same(payload.password, settings.admin_password):
        limiter.fail(who)
        raise HTTPException(status_code=401, detail="Wrong password")
    return {"token": security.make_token(settings.secret_key)}


@app.get("/api/rooms")
def list_rooms(db: Session = Depends(get_db)):
    return sorted(set(db.scalars(select(models.Device.room_id))) | {settings.default_room})


@app.post("/api/rooms/{room_id}", status_code=201)
def add_room(room_id: str, db: Session = Depends(get_db)):
    import re
    if not re.fullmatch(schemas.ROOM_PATTERN, room_id):
        raise HTTPException(status_code=422, detail="Use letters, numbers, - or _")
    automation.ensure_room(db, room_id)
    db.commit()
    return {"room_id": room_id}


@app.get("/api/readings", response_model=list[schemas.ReadingOut])
def list_readings(limit: int = 50, from_date: datetime | None = None, to_date: datetime | None = None,
                  room: str = Depends(room_query), db: Session = Depends(get_db)):
    limit = max(1, min(limit, 500))
    query = select(models.SensorReading).where(models.SensorReading.room_id == room)
    if from_date is not None:
        query = query.where(models.SensorReading.recorded_at >= from_date)
    if to_date is not None:
        query = query.where(models.SensorReading.recorded_at <= to_date)
    return list(db.scalars(query.order_by(models.SensorReading.recorded_at.desc()).limit(limit)))


@app.get("/api/readings/export")
def export_readings(days: int = 7, room: str = Depends(room_query), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=max(1, min(days, 31)))
    rows = db.scalars(select(models.SensorReading)
                      .where(models.SensorReading.room_id == room, models.SensorReading.recorded_at >= since)
                      .order_by(models.SensorReading.recorded_at).limit(600000))
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["recorded_at", "node_id", "temperature_c", "ac_on"])
    for r in rows:
        writer.writerow([r.recorded_at.isoformat(), r.node_id, r.temperature_c, r.ac_on])
    return Response(out.getvalue(), media_type="text/csv")


@app.get("/api/readings/latest", response_model=schemas.ReadingOut | None)
def latest_reading(room: str = Depends(room_query), db: Session = Depends(get_db)):
    return db.scalar(select(models.SensorReading).where(models.SensorReading.room_id == room)
                     .order_by(models.SensorReading.recorded_at.desc()).limit(1))


@app.post("/api/readings", response_model=schemas.ReadingOut, status_code=201)
def create_reading(payload: schemas.ReadingCreate, db: Session = Depends(get_db)):
    reading = automation.ingest(db, payload)
    mqtt_bridge.publish_devices(db, payload.room_id)
    return reading


@app.get("/api/devices", response_model=list[schemas.DeviceOut])
def list_devices(room: str = Depends(room_query), db: Session = Depends(get_db)):
    return list(db.scalars(select(models.Device).where(models.Device.room_id == room).order_by(models.Device.id)))


@app.patch("/api/devices/{device_id}", response_model=schemas.DeviceOut)
def update_device(device_id: int, payload: schemas.DeviceUpdate, db: Session = Depends(get_db)):
    device = db.get(models.Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    # A manual switch takes the device out of auto, so the rules do not undo it.
    if "is_on" in changes and "mode" not in changes:
        changes["mode"] = "manual"
    for key, value in changes.items():
        setattr(device, key, value)
    db.commit()
    db.refresh(device)
    mqtt_bridge.publish_devices(db, device.room_id)
    return device


@app.get("/api/automation/events", response_model=list[schemas.AutomationEventOut])
def list_automation_events(limit: int = 100, room: str = Depends(room_query), db: Session = Depends(get_db)):
    limit = max(1, min(limit, 500))
    return list(db.scalars(select(models.AutomationEvent).where(models.AutomationEvent.room_id == room)
                           .order_by(models.AutomationEvent.created_at.desc()).limit(limit)))


@app.get("/api/alerts", response_model=list[schemas.AlertOut])
def list_alerts(limit: int = 100, room: str = Depends(room_query), db: Session = Depends(get_db)):
    limit = max(1, min(limit, 500))
    return list(db.scalars(select(models.Alert).where(models.Alert.room_id == room)
                           .order_by(models.Alert.created_at.desc()).limit(limit)))


@app.patch("/api/alerts/{alert_id}/acknowledge", response_model=schemas.AlertOut)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(models.Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    db.commit()
    db.refresh(alert)
    return alert


@app.post("/api/events/smoking", status_code=201)
def smoking_event(payload: schemas.SmokingEvent, db: Session = Depends(get_db)):
    automation.add_alert(db, payload.room_id, "smoking", "warning",
                         f"Camera detected possible smoking (confidence {payload.confidence:.0%}). Please verify.")
    db.commit()
    return {"status": "recorded"}


def run_assistant(message: str, room: str, db: Session, audio_base64: str | None = None):
    devices = list(db.scalars(select(models.Device).where(models.Device.room_id == room)))
    latest = db.scalar(select(models.SensorReading).where(models.SensorReading.room_id == room)
                       .order_by(models.SensorReading.recorded_at.desc()).limit(1))
    context = {
        "room": room,
        "readings": ({
            "temperature_c": latest.temperature_c,
            "humidity_pct": latest.humidity_pct,
            "co2_ppm": latest.co2_ppm,
            "co_ppm": latest.co_ppm,
            "recorded_at": latest.recorded_at.isoformat(),
        } if latest else None),
        "devices": [
            {"type": device.device_type, "name": device.name, "is_on": device.is_on, "mode": device.mode}
            for device in devices
        ],
    }
    answer = ai_assistant.respond(message, context, audio_base64)
    device_by_type = {device.device_type: device for device in devices}
    targets = []
    for action in answer.actions:
        device = device_by_type.get(action.device_type)
        if device is None:
            raise HTTPException(status_code=409, detail=f"No {action.device_type} is registered in this room.")
        targets.append((device, action))

    for device, action in targets:
        device.is_on = action.is_on
        device.mode = "manual"
    if targets:
        db.commit()
        mqtt_bridge.publish_devices(db, room)

    return schemas.AssistantResponse(
        reply=answer.reply,
        actions=[
            schemas.AssistantActionResult(
                device_type=action.device_type,
                is_on=action.is_on,
                device_name=device.name,
            )
            for device, action in targets
        ],
    )


@app.post("/api/assistant", response_model=schemas.AssistantResponse)
def voice_assistant(payload: schemas.AssistantRequest, room: str = Depends(room_query),
                    db: Session = Depends(get_db)):
    return run_assistant(payload.message, room, db)


@app.post("/api/assistant/audio", response_model=schemas.AssistantResponse)
def voice_assistant_audio(payload: schemas.AssistantAudioRequest, room: str = Depends(room_query),
                          db: Session = Depends(get_db)):
    try:
        audio = base64.b64decode(payload.audio_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Audio must be valid base64-encoded WAV.") from exc
    if len(audio) > 2_000_000:
        raise HTTPException(status_code=413, detail="Voice clips must be 20 seconds or shorter.")
    if len(audio) < 44 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        raise HTTPException(status_code=422, detail="Audio must be a WAV recording.")
    return run_assistant("Respond to the user's spoken request.", room, db, payload.audio_base64)


@app.get("/api/power-schedules", response_model=list[schemas.PowerScheduleOut])
def list_power_schedules(room: str = Depends(room_query), db: Session = Depends(get_db)):
    return list(db.scalars(select(models.PowerSchedule).where(models.PowerSchedule.room_id == room)
                           .order_by(models.PowerSchedule.outage_start.asc())))


@app.post("/api/power-schedules", response_model=schemas.PowerScheduleOut, status_code=201)
def create_power_schedule(payload: schemas.PowerScheduleCreate, room: str = Depends(room_query),
                          db: Session = Depends(get_db)):
    item = models.PowerSchedule(**payload.model_dump(), room_id=room)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.put("/api/power-schedules/{schedule_id}", response_model=schemas.PowerScheduleOut)
def update_power_schedule(schedule_id: int, payload: schemas.PowerScheduleUpdate, db: Session = Depends(get_db)):
    item = db.get(models.PowerSchedule, schedule_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Schedule not found")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return item


@app.delete("/api/power-schedules/{schedule_id}")
def delete_power_schedule(schedule_id: int, db: Session = Depends(get_db)):
    item = db.get(models.PowerSchedule, schedule_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Schedule not found")
    db.delete(item)
    db.commit()
    return {"message": "Power schedule deleted successfully", "id": schedule_id}


@app.get("/api/twin")
def twin_state(horizon_min: int = 60, room: str = Depends(room_query), db: Session = Depends(get_db)):
    """Forecast, sensor/model faults and the MPC plan."""
    horizon_min = max(5, min(horizon_min, 240))
    now = datetime.now(timezone.utc)
    params, calibrated = automation.room_params(room)
    rows = list(db.scalars(select(models.SensorReading)
                           .where(models.SensorReading.room_id == room,
                                  models.SensorReading.recorded_at >= now - timedelta(minutes=30))
                           .order_by(models.SensorReading.recorded_at.desc()).limit(3000)))[::-1]
    latest = rows[-1] if rows else None
    ac = automation.get_device(db, "ac", room)
    ac_on = bool(ac and ac.is_on)
    points, faults, plan = [], [], None
    if latest:
        points = twin.forecast(latest.temperature_c, latest.co2_ppm, horizon_min=horizon_min,
                               outdoor_c=settings.outdoor_temp_c, occupants=settings.assumed_occupants,
                               ac_on=ac_on, p=params)
        for node in sorted({r.node_id for r in rows}):
            found = twin.detect_faults(
                [{"t": r.recorded_at, "temperature_c": r.temperature_c, "ac_on": bool(r.ac_on),
                  "occupants": settings.assumed_occupants} for r in rows if r.node_id == node],
                outdoor_c=settings.outdoor_temp_c, p=params)
            faults += [{"code": f"{node}:{f['code']}", "message": f"{node}: {f['message']}"} for f in found]
        plan = automation.mpc_plan(db, room, latest.temperature_c, ac_on, now)
    return {"online": latest is not None and now - latest.recorded_at < timedelta(minutes=2),
            "forecast": points, "faults": faults, "mpc": plan,
            "assumptions": {"outdoor_temp_c": settings.outdoor_temp_c, "occupants": settings.assumed_occupants,
                            "comfort_max_c": settings.comfort_max_c, "ac_on": ac_on, "calibrated": calibrated}}
