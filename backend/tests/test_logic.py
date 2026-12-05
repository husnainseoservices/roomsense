import unittest
from datetime import datetime, timedelta, timezone
from app.logic import rules, schedule, twin

UTC = timezone.utc
T0 = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)


class TwinTests(unittest.TestCase):
    def test_ac_cools_and_room_warms_without_it(self):
        off, _ = twin.step(26, None, minutes=30, outdoor_c=34, occupants=2, ac_on=False)
        on, _ = twin.step(26, None, minutes=30, outdoor_c=34, occupants=2, ac_on=True)
        self.assertGreater(off, 26)
        self.assertLess(on, 26)

    def test_co2_rises_with_people(self):
        _, c = twin.step(None, 500, minutes=30, outdoor_c=30, occupants=10, ac_on=False)
        self.assertGreater(c, 500)

    def test_minutes_to_cool(self):
        self.assertEqual(twin.minutes_to_cool(24, 25, outdoor_c=34, occupants=2), 0)
        self.assertGreater(twin.minutes_to_cool(31, 25, outdoor_c=34, occupants=2), 30)
        self.assertIsNone(twin.minutes_to_cool(31, -50, outdoor_c=34, occupants=2))

    def samples(self, temps, every=60):
        return [{"t": T0 + timedelta(seconds=every * i), "temperature_c": t, "ac_on": False, "occupants": 2}
                for i, t in enumerate(temps)]

    def codes(self, s):
        return [f["code"] for f in twin.detect_faults(s, outdoor_c=32)]

    def test_stuck_sensor(self):
        self.assertIn("sensor_stuck", self.codes(self.samples([27.0] * 12)))

    def test_normal_data_has_no_fault(self):
        t, temps = 27.0, []
        for _ in range(100):
            temps.append(round(t, 2))
            t, _c = twin.step(t, None, minutes=5 / 60, outdoor_c=32, occupants=2, ac_on=False)
        self.assertNotIn("model_mismatch", self.codes(self.samples(temps, every=5)))

    def test_mismatch(self):
        self.assertIn("model_mismatch", self.codes(self.samples([25, 28, 31, 34, 37])))


class RuleTests(unittest.TestCase):
    def test_alert_levels(self):
        self.assertEqual(rules.evaluate_alerts(co_ppm=50)[0][1], "critical")
        self.assertEqual(rules.evaluate_alerts(co2_ppm=1200)[0][1], "warning")
        self.assertEqual(rules.evaluate_alerts(25, 50, 500, 0, False), [])

    def test_fan(self):
        self.assertTrue(rules.fan_decision(False, 31, 500)[0])
        self.assertTrue(rules.fan_decision(False, 24, 1300)[0])
        self.assertFalse(rules.fan_decision(True, 27, 600)[0])
        self.assertTrue(rules.fan_decision(True, None, None)[0])

    def test_light(self):
        self.assertTrue(rules.light_decision(False, True, T0, None)[0])
        self.assertTrue(rules.light_decision(True, False, T0, T0 - timedelta(minutes=2))[0])
        self.assertFalse(rules.light_decision(True, False, T0, T0 - timedelta(minutes=6))[0])


class ScheduleTests(unittest.TestCase):
    def test_old_daily_schedule_still_repeats(self):
        start = datetime(2026, 9, 1, 13, 0, tzinfo=UTC)
        w = schedule.current_or_next_window(start, start + timedelta(hours=1), "daily", [], T0)
        self.assertEqual(w[0], datetime(2026, 12, 4, 13, 0, tzinfo=UTC))

    def test_weekly_uses_local_weekday(self):
        # 20:00 UTC Monday is 01:00 Tuesday in Pakistan
        start = datetime(2026, 11, 30, 20, 0, tzinfo=UTC)
        w = schedule.current_or_next_window(start, start + timedelta(hours=1), "weekly", [1], T0)
        self.assertEqual(w[0], datetime(2026, 12, 7, 20, 0, tzinfo=UTC))

    def test_window_in_progress_and_finished_once(self):
        start = T0 - timedelta(minutes=30)
        self.assertEqual(schedule.current_or_next_window(start, start + timedelta(hours=1), "daily", [], T0)[0], start)
        self.assertIsNone(schedule.current_or_next_window(start, T0, "once", [], T0))

    def test_ac(self):
        w = (T0 + timedelta(minutes=20), T0 + timedelta(minutes=80))
        self.assertTrue(schedule.ac_decision(False, 30, T0, w, 25, 30)[0])
        self.assertFalse(schedule.ac_decision(False, 30, T0, w, 25, 10)[0])
        self.assertFalse(schedule.ac_decision(True, 30, T0 + timedelta(minutes=30), w, 25, 30)[0])


if __name__ == "__main__":
    unittest.main()
