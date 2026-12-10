import unittest
from datetime import date

from studyflow.assessments import Assessment, Assignment, Exam, Quiz
from studyflow.course import Course
from studyflow.errors import NotFoundError, ValidationError

TODAY = date(2026, 12, 10)


class AssessmentTests(unittest.TestCase):
    def test_cannot_create_abstract_assessment(self):
        with self.assertRaises(TypeError):
            Assessment("Essay", "2026-12-20", 20, 5)

    def test_form_strings_are_converted(self):
        essay = Assignment("Essay", "2026-12-20", "20", "5.5")
        self.assertEqual(essay.due_date, date(2026, 12, 20))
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
                Assignment(*args)

    def test_record_score_defaults_to_out_of_100(self):
        essay = Assignment("Essay", "2026-12-20", 20, 5)
        essay.record_score(72)
        self.assertEqual(essay.score, 72)
        self.assertTrue(essay.completed)

    def test_record_score_out_of_other_total(self):
        quiz = Quiz("Quiz 1", "2026-12-20", 5, 1)
        quiz.record_score(18, out_of=20)
        self.assertEqual(quiz.score, 90)

    def test_score_above_total_is_rejected(self):
        quiz = Quiz("Quiz 1", "2026-12-20", 5, 1)
        with self.assertRaises(ValidationError):
            quiz.record_score(21, out_of=20)
        self.assertFalse(quiz.is_graded)

    def test_due_soon_depends_on_kind(self):
        # Same due date, 5 days away: only the Exam (7-day window) is "due soon".
        due = "2026-12-15"
        self.assertTrue(Exam("Final", due, 50, 20).is_due_soon(TODAY))
        self.assertFalse(Assignment("Essay", due, 20, 5).is_due_soon(TODAY))
        self.assertFalse(Quiz("Quiz", due, 5, 1).is_due_soon(TODAY))

    def test_overdue_until_completed(self):
        essay = Assignment("Essay", "2026-12-01", 20, 5)
        self.assertTrue(essay.is_overdue(TODAY))
        essay.mark_completed()
        self.assertFalse(essay.is_overdue(TODAY))

    def test_round_trip_keeps_subclass(self):
        exam = Exam("Final", "2026-12-20", 50, 20)
        exam.record_score(64)
        copy = Assessment.from_dict(exam.to_dict())
        self.assertIsInstance(copy, Exam)
        self.assertEqual(copy.to_dict(), exam.to_dict())


class CourseTests(unittest.TestCase):
    def setUp(self):
        self.course = Course("bit223", "Object Oriented Programming I")

    def test_code_is_uppercased(self):
        self.assertEqual(self.course.code, "BIT223")

    def test_no_grade_until_something_is_graded(self):
        self.course.add_assessments(Assignment("Essay", "2026-12-20", 20, 5))
        self.assertIsNone(self.course.current_grade())

    def test_weighted_grade(self):
        essay = Assignment("Essay", "2026-12-20", 20, 5)
        exam = Exam("Midterm", "2026-12-22", 30, 10)
        final = Exam("Final", "2027-01-20", 50, 20)  # not graded: ignored
        self.course.add_assessments(essay, exam, final)
        essay.record_score(80)
        exam.record_score(60)
        # (80*20 + 60*30) / (20 + 30) = 68
        self.assertAlmostEqual(self.course.current_grade(), 68)
        self.assertEqual(self.course.graded_weight(), 50)
        self.assertEqual(self.course.remaining_hours(), 20)

    def test_weights_cannot_pass_100(self):
        self.course.add_assessments(Exam("Final", "2027-01-20", 80, 20))
        with self.assertRaises(ValidationError):
            self.course.add_assessments(Assignment("A", "2026-12-20", 15, 1),
                                        Assignment("B", "2026-12-21", 15, 1))
        self.assertEqual(len(self.course.assessments), 1)  # all or nothing

    def test_assessments_list_is_a_copy(self):
        self.course.assessments.append("not an assessment")
        self.assertEqual(self.course.assessments, [])

    def test_remove_and_missing_id(self):
        essay = Assignment("Essay", "2026-12-20", 20, 5)
        self.course.add_assessments(essay)
        self.course.remove_assessment(essay.id)
        with self.assertRaises(NotFoundError):
            self.course.get_assessment(essay.id)


if __name__ == "__main__":
    unittest.main()
