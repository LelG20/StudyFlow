import unittest
from datetime import date, datetime

from studyflow.assessments import Exam, GradedAssignment, OnlineCAT, PhysicalCAT
from studyflow.course import Course
from studyflow.planner import Planner
from studyflow.reminders import (Dashboard, DueSoonReminder, OverdueReminder,
                                 StudyReminder)
from studyflow.schedule import ClassSession, Commitment

MONDAY = date(2026, 12, 14)
MONDAY_7AM = datetime(2026, 12, 14, 7, 0)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.planner = Planner()
        self.course = self.planner.add_course(Course("BIT223", "OOP I"))

    def reminders(self):
        return Dashboard(self.planner, now=MONDAY_7AM).reminders()

    def test_nothing_to_remind(self):
        self.assertEqual(self.reminders(), [])

    def test_overdue_until_marked_done(self):
        essay = GradedAssignment("Essay", "2026-12-11", 20, 5)
        self.course.add_assessments(essay)
        [reminder] = self.reminders()
        self.assertIsInstance(reminder, OverdueReminder)
        self.assertEqual(reminder.message(MONDAY),
                         "BIT223 Essay is overdue by 3 days. Mark it done once you've handed it in.")
        essay.mark_completed()
        self.assertEqual(self.reminders(), [])

    def test_due_soon_wording(self):
        cases = [("2026-12-14", "BIT223 CAT is due today."),
                 ("2026-12-15", "BIT223 CAT is due tomorrow.")]
        for due, expected in cases:
            with self.subTest(due=due):
                reminder = DueSoonReminder(OnlineCAT("CAT", due, 5, 1), self.course)
                self.assertEqual(reminder.message(MONDAY), expected)
        exam = DueSoonReminder(Exam("Final", "2026-12-18", 50, 1), self.course)
        self.assertEqual(exam.message(MONDAY), "BIT223 Final is in 4 days (Fri 18 Dec).")

    def test_due_soon_window_depends_on_kind(self):
        # Both due in 5 days: only the Exam (7-day window) gets a reminder.
        self.course.add_assessments(Exam("Final", "2026-12-19", 50, 0),
                                    GradedAssignment("Essay", "2026-12-19", 20, 0))
        self.assertEqual([r.assessment.title for r in self.reminders()], ["Final"])

    def test_todays_study_session_is_a_checkpoint(self):
        self.planner.add_slot(Commitment(0, "08:00", "18:00", "Work"))
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-30", 20, 2))
        [reminder] = self.reminders()  # due in 16 days: not "due soon" yet
        self.assertIsInstance(reminder, StudyReminder)
        self.assertEqual(reminder.message(MONDAY),
                         "Study for BIT223 Essay today, 18:00–20:00.")

    def test_order_is_overdue_then_due_soon_then_study(self):
        self.course.add_assessments(GradedAssignment("Later", "2026-12-30", 10, 1),
                                    OnlineCAT("Tomorrow", "2026-12-15", 10, 1),
                                    GradedAssignment("Late", "2026-12-10", 10, 1))
        kinds = [type(r).__name__ for r in self.reminders()]
        self.assertEqual(kinds, ["OverdueReminder", "DueSoonReminder",
                                 "StudyReminder", "StudyReminder"])

    def test_workload_warnings_come_from_scheduler(self):
        self.course.add_assessments(Exam("Midterm", "2026-12-15", 30, 10))
        dashboard = Dashboard(self.planner, now=MONDAY_7AM)
        self.assertEqual(len(dashboard.warnings), 1)
        self.assertIn("Midterm", dashboard.warnings[0])

    def test_progress_counts_a_sat_exam_as_done(self):
        self.course.add_assessments(PhysicalCAT("CAT 1", "2026-12-10", 10, 2),
                                    GradedAssignment("Essay", "2026-12-20", 20, 5))
        self.assertEqual(Dashboard(self.planner, now=MONDAY_7AM).progress(), (1, 2))

    def test_dashboard_overview(self):
        # Monday: a class 08:00-10:00 and an exam 14:00-16:00, an essay due Wednesday,
        # and two marked pieces of work in two courses.
        self.planner.add_slot(ClassSession(0, "08:00", "10:00", "BIT223"))
        final = Exam("Final", "2026-12-14", 30, 0, start="14:00", end="16:00", venue="LT2")
        essay = GradedAssignment("Essay", "2026-12-16", 20, 2)
        lab = GradedAssignment("Lab", "2026-12-01", 10, 1)
        lab.record_score(80)
        self.course.add_assessments(final, essay, lab)
        other = self.planner.add_course(Course("BIT210", "Databases"))
        midterm = Exam("Midterm", "2026-12-05", 30, 1)
        midterm.record_score(60)
        other.add_assessments(midterm)

        dashboard = Dashboard(self.planner, now=MONDAY_7AM)
        # The study session goes in the longest gap, after the exam.
        self.assertEqual([s.label() for s in dashboard.today()],
                         ["BIT223 class", "Written exam: Final", "Study: Essay"])
        first_day, hours, due = dashboard.week()[0]
        self.assertEqual((first_day, hours, [a for _, a in due]), (MONDAY, 2, [final]))
        self.assertEqual([a for _, a in dashboard.week()[2][2]], [essay])  # Wednesday
        self.assertEqual([a for _, a in dashboard.upcoming()], [final, essay])
        self.assertEqual([a for _, a in dashboard.recent_marks()], [midterm, lab])
        self.assertEqual(dashboard.average_grade(), 70)  # (80 + 60) / 2
        self.assertEqual(dashboard.next_sitting(), (self.course, final))
        self.assertEqual(self.course.upcoming(MONDAY), [final, essay])

    def test_agenda_and_month(self):
        final = Exam("Final", "2026-12-14", 30, 0, start="14:00", end="16:00")
        essay = GradedAssignment("Essay", "2026-12-16", 20, 2)
        past = GradedAssignment("Lab", "2026-12-01", 10, 1)
        self.course.add_assessments(final, essay, past)
        dashboard = Dashboard(self.planner, now=MONDAY_7AM)

        # Monday: the essay's study session in the morning (the longest free gap),
        # then the exam at 14:00. Wednesday: the essay is due.
        # Empty days and past work are left out.
        agenda = dashboard.agenda()
        self.assertEqual([day for day, _ in agenda], [MONDAY, date(2026, 12, 16)])
        self.assertEqual([item.kind for _, item in agenda[0][1]], ["StudyBlock", "Exam"])
        self.assertEqual([item for _, item in agenda[1][1]], [essay])

        weeks = dashboard.month(2026, 12)
        self.assertEqual(len(weeks), 5)                      # 30 Nov to 3 Jan, Monday first
        self.assertEqual(weeks[0][0][0], date(2026, 11, 30))
        day, work, study_hours = weeks[2][0]                 # Monday 14 December
        self.assertEqual((day, [a for _, a in work], study_hours), (MONDAY, [final], 2))

    def test_planner_finds_a_course(self):
        essay = GradedAssignment("Essay", "2026-12-16", 20, 2)
        self.course.add_assessments(essay)
        self.assertIs(self.planner.find_course(" bit223 "), self.course)  # how a class names it
        self.assertIsNone(self.planner.find_course("Church"))
        self.assertIs(self.planner.course_of(essay), self.course)
        self.assertIsNone(self.planner.course_of(GradedAssignment("Other", "2026-12-16", 10, 1)))

    def test_planner_totals(self):
        done = GradedAssignment("Done", "2026-12-20", 20, 4)
        done.mark_completed()
        self.course.add_assessments(done, GradedAssignment("Open", "2026-12-20", 20, 6))
        other = self.planner.add_course(Course("BIT210", "Databases"))
        other.add_assessments(Exam("Final", "2026-12-20", 50, 3))
        self.assertEqual(len(self.planner.all_assessments()), 3)
        self.assertEqual(self.planner.remaining_hours(MONDAY), 9)


if __name__ == "__main__":
    unittest.main()
