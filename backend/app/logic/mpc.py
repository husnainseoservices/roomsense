"""Receding-horizon (MPC) on/off AC control, solved by dynamic programming.

State: room temperature and previous AC state. Each block the AC is on or off.
Cost = energy + switching + squared discomfort + missed pre-outage target.
Only the first action is applied; the plan is solved again on the next reading.
"""
from . import twin

T_MIN, T_MAX, T_STEP = 10.0, 50.0, 0.1
N = int(round((T_MAX - T_MIN) / T_STEP)) + 1
W_ENERGY, W_SWITCH, W_COMFORT, W_TARGET = 1.0, 0.5, 2.0, 100.0


def _lookup(table, temp):
    x = min(max((temp - T_MIN) / T_STEP, 0.0), N - 1.000001)
    i = int(x)
    return table[i] + (x - i) * (table[i + 1] - table[i])


def solve(temp, ac_on, *, outage, comfort_max, comfort_needed, target_at=None, target_c=None,
          outdoor_c, occupants, block_min=5, p=twin.RoomParams()):
    """outage and comfort_needed hold one bool per block. target_at is the block
    index where an outage starts. Returns {"on", "plan", "temperatures"}."""
    horizon = len(outage)
    if horizon == 0:
        return {"on": False, "plan": [], "temperatures": [temp]}

    # The model is linear in temperature: next = a * T + b[action].
    def nxt(t, on):
        return twin.step(t, None, minutes=block_min, outdoor_c=outdoor_c,
                         occupants=occupants, ac_on=on, p=p)[0]
    b = {on: nxt(0.0, on) for on in (False, True)}
    a = nxt(1.0, False) - b[False]
    grid = [T_MIN + i * T_STEP for i in range(N)]

    def penalty(k, t_next):
        cost = 0.0
        if comfort_needed[k]:
            cost += W_COMFORT * max(0.0, t_next - comfort_max) ** 2
        if target_at is not None and k + 1 == target_at:
            cost += W_TARGET * max(0.0, t_next - target_c) ** 2
        return cost

    def q(k, t, prev, on, value):
        t_next = a * t + b[on]
        return ((W_ENERGY if on else 0.0) + (W_SWITCH if on != prev else 0.0)
                + penalty(k, t_next) + _lookup(value[on], t_next))

    def actions(k):
        return (False,) if outage[k] else (False, True)

    values = [None] * (horizon + 1)
    values[horizon] = {prev: [0.0] * N for prev in (False, True)}
    for k in range(horizon - 1, -1, -1):
        values[k] = {prev: [min(q(k, t, prev, on, values[k + 1]) for on in actions(k)) for t in grid]
                     for prev in (False, True)}

    plan, temps, prev = [], [temp], bool(ac_on)
    for k in range(horizon):
        on = min(actions(k), key=lambda u: q(k, temps[-1], prev, u, values[k + 1]))
        plan.append(on)
        temps.append(a * temps[-1] + b[on])
        prev = on
    return {"on": plan[0], "plan": plan, "temperatures": [round(t, 2) for t in temps]}
