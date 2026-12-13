import unittest
from datetime import date, datetime, time

from studyflow.assessments import Exam, GradedAssignment, TakeHomeExam
from studyflow.course import Course
from studyflow.errors import ValidationError
from studyflow.planner import Planner
from studyflow.schedule import ClassSession, Commitment, Scheduler, StudyBlock

MONDAY = date(2026, 12, 14)
MONDAY_7AM = datetime(2026, 12, 14, 7, 0)


class TimeSlotTests(unittest.TestCase):
    def test_invalid_slots_are_rejected(self):
        bad_inputs = [
            (0, "10:00", "09:00", "BIT223"),  # ends before it starts
            (7, "09:00", "10:00", "BIT223"),  # no day 7
            (0, "25:00", "26:00", "BIT223"),  # not a time
            (0, "09:00", "10:00", " "),       # empty name
        ]
        for args in bad_inputs:
            with self.subTest(args=args), self.assertRaises(ValidationError):
                ClassSession(*args)

    def test_overlaps(self):
        lecture = ClassSession(0, "09:00", "11:00", "BIT223")
        self.assertTrue(lecture.overlaps(Commitment(0, "10:00", "12:00", "Work")))
        self.assertFalse(lecture.overlaps(Commitment(0, "11:00", "12:00", "Work")))  # back to back
        self.assertFalse(lecture.overlaps(Commitment(1, "09:00", "11:00", "Work")))  # other day

    def test_each_kind_labels_itself(self):
        essay = GradedAssignment("Essay", "2026-12-20", 20, 5)
        slots = [ClassSession(0, "09:00", "10:00", "BIT223"),
                 Commitment(0, "10:00", "11:00", "Part-time job"),
                 StudyBlock(MONDAY, time(11), time(12), essay)]
        self.assertEqual([s.label() for s in slots],
                         ["BIT223 class", "Part-time job", "Study: Essay"])

    def test_study_block_takes_weekday_from_date(self):
        block = StudyBlock(MONDAY, time(9), time(10, 30), GradedAssignment("Essay", "2026-12-20", 20, 5))
        self.assertEqual(block.day_name, "Monday")
        self.assertEqual(block.duration_hours, 1.5)


class PlannerTimetableTests(unittest.TestCase):
    def test_clashing_slot_is_rejected(self):
        planner = Planner()
        planner.add_slot(ClassSession(0, "09:00", "11:00", "BIT223"))
        with self.assertRaises(ValidationError):
            planner.add_slot(Commitment(0, "10:30", "12:00", "Work"))
        self.assertEqual(len(planner.slots), 1)

    def test_round_trip_keeps_slots(self):
        planner = Planner()
        planner.add_slot(ClassSession(0, "09:00", "11:00", "BIT223"))
        planner.add_slot(Commitment(5, "14:00", "18:00", "Work"))
        copy = Planner.from_dict(planner.to_dict())
        self.assertEqual(copy.to_dict(), planner.to_dict())
        self.assertIsInstance(copy.slots[0], ClassSession)

    def test_data_saved_before_timetable_existed_still_loads(self):
        self.assertEqual(Planner.from_dict({"courses": []}).slots, [])


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.planner = Planner()
        self.course = self.planner.add_course(Course("BIT223", "OOP I"))

    def plan(self):
        return Scheduler(self.planner).build(now=MONDAY_7AM)

    def test_study_avoids_classes(self):
        self.planner.add_slot(ClassSession(0, "08:00", "10:00", "BIT223"))
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-16", 20, 2))
        blocks, _ = self.plan()
        self.assertEqual((blocks[0].date, blocks[0].start, blocks[0].end),
                         (MONDAY, time(10), time(12)))

    def test_study_avoids_exam_times(self):
        # A Monday exam from 08:00 to 15:00: the essay goes after it, not over it.
        exam = Exam("Midterm", "2026-12-14", 30, 0, start="08:00", end="15:00", venue="LT2")
        self.course.add_assessments(exam, GradedAssignment("Essay", "2026-12-16", 20, 2))
        blocks, _ = self.plan()
        self.assertEqual((blocks[0].date, blocks[0].start), (MONDAY, time(15)))
        [slot] = Scheduler(self.planner).sittings(MONDAY)
        self.assertEqual(slot.label(), "Written exam: Midterm")
        self.assertIs(slot.assessment, exam)

    def test_work_is_spread_and_done_the_day_before(self):
        # 7 hours, due Thursday: 3h Mon, 3h Tue, 1h Wed.
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-17", 20, 7))
        blocks, warnings = self.plan()
        self.assertEqual([(b.date.day, b.duration_hours) for b in blocks],
                         [(14, 3), (15, 3), (16, 1)])
        self.assertEqual(warnings, [])

    def test_take_home_exam_is_planned_after_its_paper_is_out(self):
        # Paper out Wednesday 16th, due Friday 18th: work goes on Wed and Thu only.
        paper = TakeHomeExam("Take-home", "2026-12-18", 40, 5, released="2026-12-16")
        self.course.add_assessments(paper)
        blocks, warnings = self.plan()
        self.assertEqual([(b.date.day, b.duration_hours) for b in blocks], [(16, 3), (17, 2)])
        self.assertEqual(warnings, [])

    def test_warns_when_work_does_not_fit(self):
        # 10 hours, due Wednesday: only Mon and Tue are available, 3h each.
        self.course.add_assessments(Exam("Midterm", "2026-12-16", 30, 10))
        blocks, warnings = self.plan()
        self.assertEqual(sum(b.duration_hours for b in blocks), 6)
        self.assertEqual(len(warnings), 1)
        self.assertIn("4 of 10 hours", warnings[0])

    def test_earliest_deadline_goes_first(self):
        later = GradedAssignment("Later", "2026-12-20", 20, 1)
        sooner = GradedAssignment("Sooner", "2026-12-16", 20, 1)
        self.course.add_assessments(later, sooner)
        blocks, _ = self.plan()
        monday = [b.assessment.title for b in blocks if b.date == MONDAY]
        self.assertEqual(monday, ["Sooner", "Later"])

    def test_finished_and_overdue_work_is_not_planned(self):
        done = GradedAssignment("Done", "2026-12-20", 20, 5)
        done.mark_completed()
        overdue = GradedAssignment("Missed", "2026-12-10", 20, 5)
        self.course.add_assessments(done, overdue)
        self.assertEqual(self.plan(), ([], []))

    def test_uses_longest_free_gap(self):
        # Monday is free 08:00-09:00 and 18:00-21:00: the 3-hour evening wins.
        self.planner.add_slot(Commitment(0, "09:00", "18:00", "Work"))
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-20", 20, 3))
        blocks, _ = self.plan()
        self.assertEqual((blocks[0].date, blocks[0].start, blocks[0].end),
                         (MONDAY, time(18), time(21)))

    def test_nothing_planned_before_now(self):
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-20", 20, 1))
        blocks, _ = Scheduler(self.planner).build(now=datetime(2026, 12, 14, 14, 7))
        self.assertEqual((blocks[0].date, blocks[0].start), (MONDAY, time(14, 15)))

    def test_late_evening_moves_study_to_tomorrow(self):
        # At 20:45 only 15 minutes are left before 21:00, under the 30-minute minimum.
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-20", 20, 1))
        blocks, _ = Scheduler(self.planner).build(now=datetime(2026, 12, 14, 20, 45))
        self.assertEqual((blocks[0].date, blocks[0].start), (date(2026, 12, 15), time(8)))

    def test_gaps_under_30_minutes_are_skipped(self):
        # Monday's only gap is 08:00-08:20, too short, so study starts Tuesday.
        self.planner.add_slot(Commitment(0, "08:20", "21:00", "Work"))
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-20", 20, 1))
        blocks, _ = self.plan()
        self.assertEqual(blocks[0].date, date(2026, 12, 15))


if __name__ == "__main__":
    unittest.main()
