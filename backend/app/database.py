from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

class Settings(BaseSettings):
    database_url: str
    frontend_origin: str = "http://localhost:5173"
    admin_password: str = ""       # dashboard login
    secret_key: str = ""           # signs login tokens
    auth_disabled: bool = False    # true only for local experiments
    api_key: str = ""              # used by sensor nodes and the camera script
    default_room: str = "lab1"
    outdoor_temp_c: float = 32.0
    room_volume_m3: float = 150.0
    assumed_occupants: int = 2     # PIR cannot count people
    comfort_max_c: float = 27.0
    utc_offset_hours: float = 5.0  # Pakistan
    mqtt_host: str = ""            # empty = MQTT off
    mqtt_port: int = 1883
    mqtt_user: str = ""
    mqtt_password: str = ""
    assistant_api_key: str = ""
    assistant_base_url: str = "https://api.openai.com/v1"
    assistant_model: str = "gpt-4o-mini"
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[1] / ".env", extra="ignore")

settings = Settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
