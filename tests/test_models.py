import unittest
from datetime import date

from studyflow.assessments import (Assessment, Dissertation, Exam, GradedAssignment, OnlineCAT,
                                   OnlineProctoredExam, PhysicalCAT, ProjectPresentation,
                                   ReadingAssignment)
from studyflow.course import Course
from studyflow.errors import NotFoundError, ValidationError

TODAY = date(2026, 12, 10)


class AssessmentTests(unittest.TestCase):
    def test_cannot_create_abstract_assessment(self):
        with self.assertRaises(TypeError):
            Assessment("Essay", "2026-12-20", 20, 5)

    def test_form_strings_are_converted(self):
        essay = GradedAssignment("Essay", "2026-12-20", "20", "5.5")
        self.assertEqual(essay.date, date(2026, 12, 20))
        self.assertEqual(essay.weight, 20.0)
        self.assertEqual(essay.estimated_hours, 5.5)

    def test_invalid_input_is_rejected(self):
        bad_inputs = [
            ("", "2026-12-20", 20, 5),          # empty title
            ("Essay", "next week", 20, 5),      # bad date
            ("Essay", "2026-12-20", 0, 5),      # weight must be above 0
            ("Essay", "2026-12-20", 101, 5),    # weight over 100
            ("Essay", "2026-12-20", "abc", 5),  # weight not a number
            ("Essay", "2026-12-20", 20, -1),    # negative hours
        ]
        for args in bad_inputs:
            with self.subTest(args=args), self.assertRaises(ValidationError):
                GradedAssignment(*args)

    def test_record_score_defaults_to_out_of_100(self):
        essay = GradedAssignment("Essay", "2026-12-20", 20, 5)
        essay.record_score(72)
        self.assertEqual(essay.score, 72)
        self.assertTrue(essay.is_done())

    def test_record_score_out_of_other_total(self):
        quiz = OnlineCAT("Quiz 1", "2026-12-20", 5, 1)
        quiz.record_score(18, out_of=20)
        self.assertEqual(quiz.score, 90)

    def test_score_above_total_is_rejected(self):
        quiz = OnlineCAT("Quiz 1", "2026-12-20", 5, 1)
        with self.assertRaises(ValidationError):
            quiz.record_score(21, out_of=20)
        self.assertFalse(quiz.is_graded)

    def test_due_soon_depends_on_kind(self):
        # Same due date, 5 days away: only the Exam (7-day window) is "due soon".
        due = "2026-12-15"
        self.assertTrue(Exam("Final", due, 50, 20).is_due_soon(TODAY))
        self.assertFalse(GradedAssignment("Essay", due, 20, 5).is_due_soon(TODAY))
        self.assertFalse(OnlineCAT("Quiz", due, 5, 1).is_due_soon(TODAY))

    def test_overdue_until_completed(self):
        essay = GradedAssignment("Essay", "2026-12-01", 20, 5)
        self.assertTrue(essay.is_overdue(TODAY))
        essay.mark_completed()
        self.assertFalse(essay.is_overdue(TODAY))

    def test_reading_assignment_carries_no_weight(self):
        reading = ReadingAssignment("Chapter 4", "2026-12-20", 2)
        self.assertEqual(reading.weight, 0)
        with self.assertRaises(ValidationError):
            ReadingAssignment("Chapter 4", "2026-12-20", 2, weight=10)
        with self.assertRaises(ValidationError):
            reading.record_score(10)

    def test_sitting_is_never_overdue_and_done_once_sat(self):
        for cls in (Exam, PhysicalCAT):
            with self.subTest(kind=cls.__name__):
                sitting = cls("Paper", "2026-12-01", 30, 5)
                self.assertFalse(sitting.is_overdue(TODAY))
                self.assertTrue(sitting.is_done(TODAY))
                self.assertFalse(sitting.is_done(date(2026, 11, 30)))  # the day before

    def test_sitting_times_and_venue(self):
        exam = Exam("Final", "2026-12-20", 50, 20, start="09:00", end="11:00", venue=" LT2 ")
        self.assertEqual(exam.details(), "09:00–11:00 in LT2")
        copy = Assessment.from_dict(exam.to_dict())
        self.assertEqual((copy.start, copy.end, copy.venue), (exam.start, exam.end, "LT2"))
        self.assertEqual(Exam("Final", "2026-12-20", 50, 20).details(), "")  # times are optional
        self.assertEqual(GradedAssignment("Essay", "2026-12-20", 20, 5).details(), "")

    def test_bad_sitting_times_are_rejected(self):
        bad = [{"start": "11:00", "end": "09:00"},  # ends before it starts
               {"start": "09:00"},                  # no end time
               {"start": "9am", "end": "11:00"}]    # not a time
        for times in bad:
            with self.subTest(times=times), self.assertRaises(ValidationError):
                PhysicalCAT("CAT 2", "2026-12-20", 10, 3, **times)

    def test_when_wording_depends_on_kind(self):
        # Coursework is "due"; a sitting just happens on its day.
        self.assertEqual(GradedAssignment("Essay", "2026-12-11", 20, 5).when(TODAY), "due tomorrow")
        self.assertEqual(OnlineCAT("CAT 1", "2026-12-15", 10, 1).when(TODAY), "due in 5 days")
        self.assertEqual(Exam("Final", "2026-12-11", 50, 20).when(TODAY), "tomorrow")
        self.assertEqual(PhysicalCAT("CAT 2", "2026-12-07", 10, 3).when(TODAY), "3 days ago")

    def test_old_saved_kinds_still_load(self):
        old = {"kind": "Quiz", "id": "ab12cd34", "title": "Quiz 1", "due_date": "2026-12-20",
               "weight": 5, "estimated_hours": 1, "score": None, "completed": False}
        quiz = Assessment.from_dict(old)
        self.assertIsInstance(quiz, OnlineCAT)
        self.assertEqual(quiz.date, date(2026, 12, 20))

    def test_less_than_sorts_by_date_then_title(self):
        exam = Exam("Final", "2026-12-20", 50, 20)
        essay = GradedAssignment("Essay", "2026-12-15", 20, 5)
        cat = OnlineCAT("CAT", "2026-12-15", 10, 1)
        self.assertTrue(essay < exam)
        self.assertEqual(sorted([exam, essay, cat]), [cat, essay, exam])
        with self.assertRaises(TypeError):
            exam < 5

    def test_round_trip_keeps_subclass(self):
        exam = Exam("Final", "2026-12-20", 50, 20)
        exam.record_score(64)
        copy = Assessment.from_dict(exam.to_dict())
        self.assertIsInstance(copy, Exam)
        self.assertEqual(copy.to_dict(), exam.to_dict())


class ExamKindTests(unittest.TestCase):
    """The four kinds of final exam, each with its own extra details."""

    def test_project_presentation_is_a_sitting_with_a_panel(self):
        demo = ProjectPresentation("StudyFlow demo", "2026-12-20", 60, 30, start="10:00",
                                   end="10:30", venue="Lab 3", panel=" Dr Otieno, Ms Wanjiru ")
        self.assertFalse(demo.has_deadline)
        self.assertEqual(demo.when(TODAY), "in 10 days")  # sat on its day, never "due"
        self.assertEqual(demo.details(), "10:00–10:30 in Lab 3 · panel: Dr Otieno, Ms Wanjiru")
        self.assertEqual(ProjectPresentation("Demo", "2026-12-20", 60, 30).details(), "")
        copy = Assessment.from_dict(demo.to_dict())
        self.assertIsInstance(copy, ProjectPresentation)
        self.assertEqual(copy.to_dict(), demo.to_dict())

    def test_online_proctored_exam_is_a_sitting_on_a_platform(self):
        exam = OnlineProctoredExam("Final", "2026-12-18", 40, 8, start="14:00", end="16:00",
                                   platform=" Moodle with Proctorio ")
        self.assertFalse(exam.has_deadline)
        self.assertEqual(exam.when(TODAY), "in 8 days")  # sat on its day, never "due"
        self.assertEqual(exam.details(), "14:00–16:00 online via Moodle with Proctorio")
        self.assertEqual(OnlineProctoredExam("Final", "2026-12-18", 40, 8).details(), "online")
        self.assertTrue(exam.is_done(date(2026, 12, 19)))  # done once its day has passed
        copy = Assessment.from_dict(exam.to_dict())
        self.assertIsInstance(copy, OnlineProctoredExam)
        self.assertEqual(copy.to_dict(), exam.to_dict())
        with self.assertRaises(ValidationError):  # Sitting still checks the times
            OnlineProctoredExam("Final", "2026-12-18", 40, 8, start="16:00", end="14:00")

    def test_dissertation_supervisor_and_word_count(self):
        thesis = Dissertation("Thesis", "2027-04-01", 100, 120,
                              supervisor="Dr Kamau", word_count="10000")
        self.assertTrue(thesis.has_deadline)
        self.assertEqual(thesis.word_count, 10000)
        self.assertEqual(thesis.details(), "10,000 words · supervisor: Dr Kamau")
        self.assertEqual(Dissertation("Thesis", "2027-04-01", 100, 120, word_count="").details(), "")
        self.assertEqual(Assessment.from_dict(thesis.to_dict()).to_dict(), thesis.to_dict())
        with self.assertRaises(ValidationError):
            Dissertation("Thesis", "2027-04-01", 100, 120, word_count="0")

    def test_each_kind_lists_its_form_fields(self):
        self.assertEqual(GradedAssignment.extra_fields, ())
        self.assertEqual(Exam.extra_fields, ("start", "end", "venue"))
        self.assertEqual(ProjectPresentation.extra_fields, ("start", "end", "venue", "panel"))
        self.assertEqual(OnlineProctoredExam.extra_fields, ("start", "end", "platform"))


class CourseTests(unittest.TestCase):
    def setUp(self):
        self.course = Course("bit223", "Object Oriented Programming I")

    def test_code_is_uppercased(self):
        self.assertEqual(self.course.code, "BIT223")

    def test_no_grade_until_something_is_graded(self):
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-20", 20, 5))
        self.assertIsNone(self.course.current_grade())

    def test_weighted_grade(self):
        essay = GradedAssignment("Essay", "2026-12-20", 20, 5)
        exam = Exam("Midterm", "2026-12-22", 30, 10)
        final = Exam("Final", "2027-01-20", 50, 20)  # not graded: ignored
        self.course.add_assessments(essay, exam, final)
        essay.record_score(80)
        exam.record_score(60)
        # (80*20 + 60*30) / (20 + 30) = 68
        self.assertAlmostEqual(self.course.current_grade(), 68)
        self.assertEqual(self.course.graded_weight(), 50)
        self.assertEqual(self.course.remaining_hours(TODAY), 20)

    def test_reading_counts_toward_hours_not_grade(self):
        essay = GradedAssignment("Essay", "2026-12-20", 20, 5)
        self.course.add_assessments(essay, ReadingAssignment("Chapter 4", "2026-12-20", 2))
        essay.record_score(70)
        self.assertEqual(self.course.current_grade(), 70)
        self.assertEqual(self.course.total_weight(), 20)
        self.assertEqual(self.course.remaining_hours(TODAY), 2)

    def test_weights_cannot_pass_100(self):
        self.course.add_assessments(Exam("Final", "2027-01-20", 80, 20))
        with self.assertRaises(ValidationError):
            self.course.add_assessments(GradedAssignment("A", "2026-12-20", 15, 1),
                                        GradedAssignment("B", "2026-12-21", 15, 1))
        self.assertEqual(len(self.course.assessments), 1)  # all or nothing

    def test_update_assessment_changes_only_what_is_given(self):
        essay = GradedAssignment("Essay", "2026-12-20", 20, 5)
        essay.record_score(70)
        self.course.add_assessments(essay)
        updated = self.course.update_assessment(essay.id, title="Long essay", weight="25")
        self.assertEqual((updated.title, updated.weight), ("Long essay", 25))
        self.assertEqual((updated.id, updated.score, updated.date), (essay.id, 70, essay.date))
        self.assertIs(self.course.get_assessment(essay.id), updated)

    def test_update_can_change_the_kind(self):
        exam = Exam("Final", "2026-12-20", 40, 12, start="09:00", end="12:00", venue="Main Hall")
        exam.record_score(64)
        self.course.add_assessments(exam)
        online = self.course.update_assessment(
            exam.id, kind="OnlineProctoredExam", title="Final", date="2026-12-20", weight=40,
            estimated_hours=12, start="09:00", end="12:00", platform="Moodle")
        self.assertIsInstance(online, OnlineProctoredExam)
        self.assertEqual((online.id, online.score), (exam.id, 64))  # same assessment, same mark
        self.assertEqual(online.details(), "09:00–12:00 online via Moodle")  # the venue is gone
        # A reading carries no mark, so the mark is dropped rather than refused.
        reading = self.course.update_assessment(online.id, kind="ReadingAssignment", title="Notes",
                                                date="2026-12-20", weight=0, estimated_hours=2)
        self.assertIsInstance(reading, ReadingAssignment)
        self.assertIsNone(reading.score)
        self.assertEqual(len(self.course), 1)

    def test_bad_update_changes_nothing(self):
        exam = Exam("Final", "2026-12-20", 60, 20, start="09:00", end="11:00")
        essay = GradedAssignment("Essay", "2026-12-18", 30, 5)
        self.course.add_assessments(exam, essay)
        for changes in ({"weight": 50},                     # would make 110%
                        {"title": ""},                      # empty title
                        {"start": "12:00", "end": "11:00"}):  # ends before it starts
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                target = essay if "weight" in changes else exam
                self.course.update_assessment(target.id, **changes)
        self.assertEqual(self.course.assessments, [exam, essay])  # the same objects, untouched
        self.assertEqual(essay.weight, 30)

    def test_len_counts_assessments(self):
        self.assertEqual(len(self.course), 0)
        self.course.add_assessments(GradedAssignment("Essay", "2026-12-20", 20, 5),
                                    ReadingAssignment("Chapter 4", "2026-12-20", 2))
        self.assertEqual(len(self.course), 2)

    def test_assessments_list_is_a_copy(self):
        self.course.assessments.append("not an assessment")
        self.assertEqual(self.course.assessments, [])

    def test_remove_and_missing_id(self):
        essay = GradedAssignment("Essay", "2026-12-20", 20, 5)
        self.course.add_assessments(essay)
        self.course.remove_assessment(essay.id)
        with self.assertRaises(NotFoundError):
            self.course.get_assessment(essay.id)


if __name__ == "__main__":
    unittest.main()
