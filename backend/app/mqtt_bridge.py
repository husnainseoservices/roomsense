"""Optional MQTT link. Topics: smartroom/<room>/readings and smartroom/<room>/devices."""
import json
import logging
from sqlalchemy import select
from . import automation, models, schemas
from .database import SessionLocal, settings

log = logging.getLogger("uvicorn.error")
client = None


def publish_devices(db, room: str):
    if client is None:
        return
    devices = db.scalars(select(models.Device).where(models.Device.room_id == room))
    state = {d.device_type: d.is_on for d in devices}
    client.publish(f"smartroom/{room}/devices", json.dumps(state), qos=1, retain=True)


def _on_connect(c, userdata, flags, reason_code, properties):
    log.info("MQTT connected: %s", reason_code)
    c.subscribe("smartroom/+/readings", qos=1)


def _on_message(c, userdata, message):
    try:
        data = json.loads(message.payload)
        data["room_id"] = message.topic.split("/")[1]  # the topic decides the room
        payload = schemas.ReadingCreate.model_validate(data)
        with SessionLocal() as db:
            automation.ingest(db, payload)
            publish_devices(db, payload.room_id)
    except Exception:
        log.exception("Bad MQTT message on %s", message.topic)


def start():
    global client
    if not settings.mqtt_host:
        return
    import paho.mqtt.client as mqtt
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if settings.mqtt_user:
        client.username_pw_set(settings.mqtt_user, settings.mqtt_password)
    client.on_connect = _on_connect
    client.on_message = _on_message
    client.connect_async(settings.mqtt_host, settings.mqtt_port)
    client.loop_start()


def stop():
    if client is not None:
        client.loop_stop()
        client.disconnect()
