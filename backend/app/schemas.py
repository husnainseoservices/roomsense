from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


ROOM_PATTERN = r"^[A-Za-z0-9_-]{1,40}$"


class ReadingCreate(BaseModel):
    room_id: str = Field(default="lab1", pattern=ROOM_PATTERN)
    node_id: str = Field(default="node1", pattern=ROOM_PATTERN)
    temperature_c: float | None = Field(default=None, ge=-40, le=85)
    humidity_pct: float | None = Field(default=None, ge=0, le=100)
    co2_ppm: float | None = Field(default=None, ge=0, le=40000)
    co_ppm: float | None = Field(default=None, ge=0, le=10000)
    motion_detected: bool | None = None
    smoke_detected: bool | None = None


class ReadingOut(ReadingCreate):
    id: int
    recorded_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DeviceOut(BaseModel):
    id: int
    name: str
    device_type: str
    is_on: bool
    mode: str
    model_config = ConfigDict(from_attributes=True)


class DeviceUpdate(BaseModel):
    is_on: bool | None = None
    mode: Literal["manual", "auto"] | None = None


class AlertOut(BaseModel):
    id: int
    category: str
    message: str
    severity: str
    created_at: datetime
    acknowledged: bool
    model_config = ConfigDict(from_attributes=True)


class AutomationEventOut(BaseModel):
    id: int
    device_id: int | None
    device_name: str
    action: str
    reason: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class PowerScheduleBase(BaseModel):
    title: str = Field(default="Electricity outage", min_length=1, max_length=120)
    outage_start: datetime
    outage_end: datetime
    target_temperature_c: float = Field(default=25.0, ge=16, le=35)
    precool_minutes: int = Field(default=30, ge=0, le=240)
    recurrence: Literal["once", "daily", "weekly"] = "once"
    weekdays: list[int] = Field(default_factory=list)
    enabled: bool = True

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.outage_end <= self.outage_start:
            raise ValueError("Outage end must be later than outage start.")
        if any(day < 0 or day > 6 for day in self.weekdays):
            raise ValueError("Weekdays must be between 0 and 6 (Monday to Sunday).")
        if self.recurrence == "weekly" and not self.weekdays:
            raise ValueError("Select at least one weekday for a weekly schedule.")
        return self


class PowerScheduleCreate(PowerScheduleBase):
    pass


class PowerScheduleUpdate(PowerScheduleBase):
    pass


class PowerScheduleOut(PowerScheduleBase):
    id: int
    created_at: datetime
    updated_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class LoginIn(BaseModel):
    password: str = Field(max_length=200)


class SmokingEvent(BaseModel):
    room_id: str = Field(default="lab1", pattern=ROOM_PATTERN)
    confidence: float = Field(ge=0, le=1)


class AssistantRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1200)

    @field_validator("message")
    @classmethod
    def message_is_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank.")
        return value


class AssistantAudioRequest(BaseModel):
    audio_base64: str = Field(min_length=1, max_length=2_800_000)


class AssistantAction(BaseModel):
    device_type: Literal["light", "fan", "ac"]
    is_on: bool


class AssistantReply(BaseModel):
    reply: str = Field(min_length=1, max_length=600)
    actions: list[AssistantAction] = Field(max_length=3)

    @model_validator(mode="after")
    def actions_are_unique(self):
        types = [action.device_type for action in self.actions]
        if len(types) != len(set(types)):
            raise ValueError("Only one action per device type is allowed.")
        return self


class AssistantActionResult(AssistantAction):
    device_name: str


class AssistantResponse(BaseModel):
    reply: str
    actions: list[AssistantActionResult]
