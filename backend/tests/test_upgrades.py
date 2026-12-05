import random, sys, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from app.logic import calibrate, mpc, rooms, security, twin

sys.path.append(str(Path(__file__).resolve().parents[2] / "Vision"))
from confirm import Confirmer


def solve(temp, n=36, **kw):
    args = dict(outage=[False] * n, comfort_max=27, comfort_needed=[True] * n, outdoor_c=34, occupants=2)
    args.update(kw)
    return mpc.solve(temp, False, **args)


class MpcTests(unittest.TestCase):
    def test_hot_room_cools_and_cool_room_does_not(self):
        self.assertTrue(solve(31)["on"])
        self.assertFalse(solve(22, n=6)["on"])

    def test_precools_and_never_runs_in_outage(self):
        outage = [False] * 12 + [True] * 12
        r = solve(28, n=24, outage=outage, comfort_needed=[False] * 24, target_at=12, target_c=25)
        self.assertFalse(any(r["plan"][12:]))
        self.assertLess(r["temperatures"][12], 25.6)

    def test_empty_room_saves_energy(self):
        self.assertFalse(any(solve(31, comfort_needed=[False] * 36)["plan"]))


class CalibrationTests(unittest.TestCase):
    def test_recovers_known_room(self):
        random.seed(1)
        true = twin.RoomParams(tau_h=2.0, q_person=0.4, q_ac=5.0)
        t, temp, ac, data = datetime(2026, 1, 1, tzinfo=timezone.utc), 30.0, False, []
        for i in range(1500):
            if i % 40 == 0:
                ac = not ac
            data.append({"t": t, "temperature_c": temp + random.gauss(0, 0.02), "ac_on": ac})
            temp, _ = twin.step(temp, None, minutes=1, outdoor_c=33, occupants=2, ac_on=ac, p=true)
            t += timedelta(minutes=1)
        r = calibrate.fit(data, outdoor_c=33, occupants=2)
        self.assertAlmostEqual(r["tau_h"], 2.0, delta=0.4)
        self.assertAlmostEqual(r["q_ac"], 5.0, delta=0.6)
        self.assertLess(r["test_rmse_c"], r["baseline_rmse_c"])

    def test_too_little_data(self):
        with self.assertRaises(ValueError):
            calibrate.fit([], outdoor_c=30, occupants=1)


class OtherTests(unittest.TestCase):
    def test_tokens(self):
        tok = security.make_token("s", now=1000)
        self.assertTrue(security.check_token("s", tok, now=2000))
        self.assertFalse(security.check_token("other", tok, now=2000))
        self.assertFalse(security.check_token("s", tok, now=10**9))
        self.assertFalse(security.check_token("s", "junk"))
        self.assertFalse(security.same("", ""))

    def test_limiter(self):
        lim = security.Limiter(limit=2, window=10)
        lim.fail("a", now=0); lim.fail("a", now=1)
        self.assertTrue(lim.blocked("a", now=2))
        self.assertFalse(lim.blocked("a", now=20))

    def test_combine_nodes(self):
        r = rooms.combine([{"temperature_c": 20, "co2_ppm": 500, "motion_detected": False},
                           {"temperature_c": 30, "co2_ppm": 900, "motion_detected": True}])
        self.assertEqual((r["temperature_c"], r["co2_ppm"], r["motion_detected"]), (25, 900, True))
        self.assertIsNone(r["co_ppm"])

    def test_confirmer(self):
        c = Confirmer(window=5, needed=3, cooldown_s=10)
        self.assertEqual([c.update(True, i) for i in range(6)], [False, False, True, False, False, False])
        self.assertTrue(c.update(True, 20))


if __name__ == "__main__":
    unittest.main()
