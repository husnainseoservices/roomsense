"""create_all() never alters existing tables, so add the new columns by hand."""
from sqlalchemy import inspect, text

ROOM = "VARCHAR(40) NOT NULL DEFAULT 'lab1'"
NEW_COLUMNS = {
    "sensor_readings": {"motion_detected": "BOOLEAN", "smoke_detected": "BOOLEAN", "ac_on": "BOOLEAN",
                        "room_id": ROOM, "node_id": "VARCHAR(40) NOT NULL DEFAULT 'node1'"},
    "devices": {"room_id": ROOM},
    "alerts": {"room_id": ROOM},
    "automation_events": {"room_id": ROOM},
    "power_schedules": {"room_id": ROOM},
}


def add_missing_columns(engine):
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, columns in NEW_COLUMNS.items():
            existing = {c["name"] for c in inspector.get_columns(table)}
            for name, sql_type in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
