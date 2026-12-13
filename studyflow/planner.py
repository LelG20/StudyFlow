"""The Planner: the top-level object that holds all of a student's data."""

from .course import Course
from .errors import NotFoundError, ValidationError
from .schedule import WeeklySlot


class Planner:
    """Everything StudyFlow knows about one student: courses and the weekly
    timetable. Storage saves and loads this."""

    def __init__(self):
        self._courses = []
        self._slots = []

    @property
    def courses(self):
        return list(self._courses)

    def add_course(self, course):
        self._courses.append(course)
        return course

    def get_course(self, course_id):
        for course in self._courses:
            if course.id == course_id:
                return course
        raise NotFoundError(f"No course with id {course_id}.")

    def remove_course(self, course_id):
        self._courses.remove(self.get_course(course_id))

    def find_course(self, code):
        """The course with this code, ignoring letter case, or None.
        A timetabled class names its course by code, e.g. "BIT223"."""
        for course in self._courses:
            if course.code.lower() == code.strip().lower():
                return course
        return None

    def course_of(self, assessment):
        """The course an assessment belongs to, or None."""
        for course in self._courses:
            if assessment in course.assessments:  # `in` compares identity: Assessment has no __eq__
                return course
        return None

    def all_assessments(self):
        return [a for course in self._courses for a in course.assessments]

    def remaining_hours(self, today=None):
        # Each Course already knows its own remaining hours; the Planner just adds them up.
        return sum(course.remaining_hours(today) for course in self._courses)

    # ---- Weekly timetable ----

    @property
    def slots(self):
        return sorted(self._slots, key=lambda s: (s.day, s.start))

    def add_slot(self, slot):
        for existing in self._slots:
            if slot.overlaps(existing):
                raise ValidationError(f"That clashes with {existing}.")
        self._slots.append(slot)
        return slot

    def remove_slot(self, slot_id):
        for slot in self._slots:
            if slot.id == slot_id:
                self._slots.remove(slot)
                return
        raise NotFoundError(f"No timetable entry with id {slot_id}.")

    # ---- Saving and loading ----

    def to_dict(self):
        return {"courses": [c.to_dict() for c in self._courses],
                "slots": [s.to_dict() for s in self._slots]}

    @classmethod
    def from_dict(cls, data):
        planner = cls()
        for course_data in data["courses"]:
            planner.add_course(Course.from_dict(course_data))
        # .get: files saved before the timetable existed have no "slots" key.
        for slot_data in data.get("slots", []):
            planner.add_slot(WeeklySlot.from_dict(slot_data))
        return planner
