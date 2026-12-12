import unittest

from seed_demo import build_demo
from studyflow.reminders import Dashboard


class DemoDataTests(unittest.TestCase):
    def test_demo_data_builds_and_shows_every_reminder_kind(self):
        # If a model change breaks the demo data, this fails before the live demo does.
        planner = build_demo()
        self.assertEqual(len(planner.courses), 3)
        levels = {r.level for r in Dashboard(planner).reminders()}
        self.assertLessEqual({"overdue", "soon"}, levels)


if __name__ == "__main__":
    unittest.main()
