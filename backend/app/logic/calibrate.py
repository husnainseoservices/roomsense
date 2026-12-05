"""Fit the thermal model dT/dt = (Tout - T)/tau + gain - q_ac*ac by least squares."""
import math
from . import twin


def intervals(samples, min_gap=5.0, max_gap=15.0):
    """samples: oldest first (t, temperature_c, ac_on). Keeps intervals where the AC did not change."""
    out, ref = [], None
    for s in samples:
        if s["temperature_c"] is None:
            continue
        if ref is None or s["ac_on"] != ref["ac_on"]:
            ref = s
            continue
        gap = (s["t"] - ref["t"]).total_seconds() / 60
        if gap < min_gap:
            continue
        if gap <= max_gap:
            out.append((ref["temperature_c"], s["temperature_c"], gap, bool(ref["ac_on"])))
        ref = s
    return out


def _solve3(m, v):
    m = [row[:] + [v[i]] for i, row in enumerate(m)]
    for c in range(3):
        pivot = max(range(c, 3), key=lambda r: abs(m[r][c]))
        if abs(m[pivot][c]) < 1e-9:
            raise ValueError("Data does not vary enough to fit (need AC on and off, and changing temperature).")
        m[c], m[pivot] = m[pivot], m[c]
        for r in range(3):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][3] / m[i][i] for i in range(3)]


def fit(samples, *, outdoor_c, occupants, train_fraction=0.7):
    data = intervals(samples)
    cut = int(len(data) * train_fraction)
    train, test = data[:cut], data[cut:]
    if len(train) < 20 or len(test) < 5:
        raise ValueError(f"Not enough data: {len(data)} usable intervals, need at least 30.")
    xtx, xty = [[0.0] * 3 for _ in range(3)], [0.0] * 3
    for t0, t1, gap, ac in train:
        x = (outdoor_c - (t0 + t1) / 2, 1.0, -1.0 if ac else 0.0)
        y = (t1 - t0) / (gap / 60)
        for i in range(3):
            xty[i] += x[i] * y
            for j in range(3):
                xtx[i][j] += x[i] * x[j]
    k, gain, q_ac = _solve3(xtx, xty)
    if k <= 0 or q_ac <= 0:
        raise ValueError("Fit is not physical. Check --outdoor and that the AC state matched the real AC.")
    q_person = max(0.0, gain / occupants) if occupants else 0.0
    params = twin.RoomParams(tau_h=1 / k, q_person=q_person, q_ac=q_ac)

    def rmse(errors):
        return math.sqrt(sum(e * e for e in errors) / len(errors))
    model = [t1 - twin.step(t0, None, minutes=gap, outdoor_c=outdoor_c, occupants=occupants,
                            ac_on=ac, p=params)[0] for t0, t1, gap, ac in test]
    return {"tau_h": round(params.tau_h, 3), "q_person": round(q_person, 3), "q_ac": round(q_ac, 3),
            "test_rmse_c": round(rmse(model), 3),
            "baseline_rmse_c": round(rmse([t1 - t0 for t0, t1, _, _ in test]), 3),
            "train_intervals": len(train), "test_intervals": len(test)}
