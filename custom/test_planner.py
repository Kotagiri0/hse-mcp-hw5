import unittest
from datetime import date

from planner import Day, Task, plan_deadlines


class PlannerTests(unittest.TestCase):
    def test_earlier_deadline_first(self):
        tasks = [
            Task(name="Python", deadline=date(2026, 12, 22), minutes=90),
            Task(name="Math", deadline=date(2026, 12, 21), minutes=60),
        ]
        days = [
            Day(date=date(2026, 12, 22), minutes=60),
            Day(date=date(2026, 12, 21), minutes=90),
        ]
        result = plan_deadlines(tasks, days)
        self.assertTrue(result["feasible"])
        self.assertEqual(result["days"][0]["work"], [
            {"task": "Math", "minutes": 60},
            {"task": "Python", "minutes": 30},
        ])
        self.assertEqual(result["days"][1]["work"], [{"task": "Python", "minutes": 60}])

    def test_shortage_before_deadline(self):
        tasks = [Task(name="Math", deadline=date(2026, 12, 21), minutes=90)]
        days = [
            Day(date=date(2026, 12, 21), minutes=30),
            Day(date=date(2026, 12, 22), minutes=100),
        ]
        result = plan_deadlines(tasks, days)
        self.assertFalse(result["feasible"])
        self.assertEqual(result["missing_minutes"], 60)
        self.assertEqual(result["unplanned"][0]["deadline"], "2026-12-21")
        self.assertEqual(result["days"][1]["free_minutes"], 100)

    def test_duplicate_day_rejected(self):
        day = Day(date=date(2026, 12, 21), minutes=30)
        with self.assertRaises(ValueError):
            plan_deadlines([], [day, day])

    def test_no_tasks(self):
        self.assertTrue(plan_deadlines([], [])["feasible"])


if __name__ == "__main__":
    unittest.main()
