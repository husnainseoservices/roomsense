"""Alert thresholds and automation decisions. Pure Python."""
from datetime import timedelta

FAN_ON_TEMP = 30.0
FAN_OFF_TEMP = 28.0
CO2_FAN_ON = 1200.0
CO2_FAN_OFF = 900.0
LIGHT_OFF_DELAY = timedelta(minutes=5)


def evaluate_alerts(temperature_c=None, humidity_pct=None, co2_ppm=None, co_ppm=None, smoke_detected=None):
    """Return (category, severity, message). Example limits, not certified safety values."""
    out = []
    if co_ppm is not None and co_ppm >= 35:
        out.append(("co", "critical", f"Carbon monoxide {co_ppm:g} ppm. Leave the room and check a certified alarm."))
    elif co_ppm is not None and co_ppm >= 9:
        out.append(("co", "warning", f"Carbon monoxide raised: {co_ppm:g} ppm."))
    if smoke_detected:
        out.append(("smoke", "critical", "Smoke detected in the room."))
    if co2_ppm is not None and co2_ppm >= 2000:
        out.append(("co2", "critical", f"CO2 very high: {co2_ppm:g} ppm. Ventilate now."))
    elif co2_ppm is not None and co2_ppm >= 1000:
        out.append(("co2", "warning", f"CO2 elevated: {co2_ppm:g} ppm. Open a window."))
    if temperature_c is not None and temperature_c >= 35:
        out.append(("temperature", "warning", f"High temperature: {temperature_c:g} °C."))
    if humidity_pct is not None and (humidity_pct > 70 or humidity_pct < 30):
        out.append(("humidity", "info", f"Humidity outside 30-70%: {humidity_pct:g}%."))
    return out


def fan_decision(is_on, temperature_c, co2_ppm):
    """Return (new_state, reason). Missing values never switch the fan off."""
    if temperature_c is not None and temperature_c >= FAN_ON_TEMP:
        return True, f"Temperature {temperature_c:.1f} °C reached {FAN_ON_TEMP:.0f} °C."
    if co2_ppm is not None and co2_ppm >= CO2_FAN_ON:
        return True, f"CO2 {co2_ppm:.0f} ppm reached {CO2_FAN_ON:.0f} ppm."
    temp_ok = temperature_c is not None and temperature_c <= FAN_OFF_TEMP
    co2_ok = co2_ppm is None or co2_ppm <= CO2_FAN_OFF
    if is_on and temp_ok and co2_ok:
        return False, f"Temperature back to {temperature_c:.1f} °C and air acceptable."
    return is_on, ""


def light_decision(is_on, motion, now, last_motion_at):
    if motion is None:
        return is_on, ""
    if motion:
        return True, "Motion detected."
    if is_on and (last_motion_at is None or now - last_motion_at >= LIGHT_OFF_DELAY):
        return False, f"No motion for {int(LIGHT_OFF_DELAY.total_seconds() // 60)} minutes."
    return is_on, ""
