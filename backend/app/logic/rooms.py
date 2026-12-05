"""Combine the latest reading of every node in a room."""


def combine(readings):
    """readings: dicts, one per node. Mean climate, worst-case gas, any motion or smoke."""
    def values(key):
        return [r[key] for r in readings if r.get(key) is not None]

    def mean(key):
        v = values(key)
        return sum(v) / len(v) if v else None

    def worst(key):
        return max(values(key), default=None)

    def any_true(key):
        v = values(key)
        return any(v) if v else None

    return {"temperature_c": mean("temperature_c"), "humidity_pct": mean("humidity_pct"),
            "co2_ppm": worst("co2_ppm"), "co_ppm": worst("co_ppm"),
            "motion_detected": any_true("motion_detected"), "smoke_detected": any_true("smoke_detected")}
