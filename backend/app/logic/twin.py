"""Physics model behind the digital twin. Pure Python, no third-party imports.

Temperature:  dT/dt = (T_out - T) / tau + occupants * q_person - ac_on * q_ac
CO2:          dC/dt = occupants * G / V * 1e6 - ach * (C - C_out)
Time is in hours.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class RoomParams:
    tau_h: float = 3.0            # thermal time constant (hours)
    q_person: float = 0.25        # degC/hour added per person
    q_ac: float = 6.0             # degC/hour removed by the AC
    volume_m3: float = 150.0
    ach: float = 1.0              # air changes per hour
    co2_per_person: float = 0.018 # m3/hour, seated adult
    co2_outdoor: float = 420.0


def step(temp, co2, *, minutes, outdoor_c, occupants, ac_on, p=RoomParams()):
    """Advance temperature and CO2 by `minutes` (either may be None)."""
    remaining = max(0.0, minutes)
    while remaining > 0:
        dt = min(1.0, remaining) / 60.0
        if temp is not None:
            temp += dt * ((outdoor_c - temp) / p.tau_h + occupants * p.q_person
                          - (p.q_ac if ac_on else 0.0))
        if co2 is not None:
            co2 += dt * (occupants * p.co2_per_person / p.volume_m3 * 1e6
                         - p.ach * (co2 - p.co2_outdoor))
        remaining -= 1.0
    return temp, co2


def forecast(temp, co2, *, horizon_min, outdoor_c, occupants, ac_on, every_min=5, p=RoomParams()):
    points = [{"minute": 0, "temperature_c": temp, "co2_ppm": co2}]
    for minute in range(every_min, horizon_min + 1, every_min):
        temp, co2 = step(temp, co2, minutes=every_min, outdoor_c=outdoor_c,
                         occupants=occupants, ac_on=ac_on, p=p)
        points.append({"minute": minute,
                       "temperature_c": None if temp is None else round(temp, 2),
                       "co2_ppm": None if co2 is None else round(co2)})
    return points


def minutes_to_cool(temp, target, *, outdoor_c, occupants, max_min=240, p=RoomParams()):
    """AC run time needed to reach target, or None if not reachable in max_min."""
    for minute in range(0, max_min + 1):
        if temp <= target:
            return minute
        temp, _ = step(temp, None, minutes=1, outdoor_c=outdoor_c,
                       occupants=occupants, ac_on=True, p=p)
    return None


def detect_faults(samples, *, outdoor_c, p=RoomParams(), residual_limit=1.5,
                  consecutive=3, stuck_count=12):
    """samples: oldest first, dicts with t (datetime), temperature_c, ac_on, occupants.

    The residual is measured minus predicted temperature. The prediction runs from
    a reference sample at least 1 minute old, so frequent readings still show drift.
    """
    data = [s for s in samples if s.get("temperature_c") is not None]
    faults = []
    tail = [s["temperature_c"] for s in data[-stuck_count:]]
    if len(tail) == stuck_count and len(set(tail)) == 1:
        faults.append({"code": "sensor_stuck",
                       "message": f"Temperature has read exactly {tail[0]} °C for {stuck_count} samples."})

    residuals = []
    ref = None
    for s in data:
        if ref is None:
            ref = s
            continue
        gap = (s["t"] - ref["t"]).total_seconds() / 60.0
        if gap < 1.0:
            continue
        if gap <= 15.0:  # a longer gap means the node was offline
            predicted, _ = step(ref["temperature_c"], None, minutes=gap, outdoor_c=outdoor_c,
                                occupants=ref["occupants"], ac_on=ref["ac_on"], p=p)
            residuals.append(s["temperature_c"] - predicted)
        ref = s
    recent = residuals[-consecutive:]
    if len(recent) == consecutive and (all(r > residual_limit for r in recent)
                                       or all(r < -residual_limit for r in recent)):
        faults.append({"code": "model_mismatch",
                       "message": "Measured temperature keeps departing from the twin's prediction. "
                                  "Check the sensor, the AC, and open windows or doors."})
    return faults
