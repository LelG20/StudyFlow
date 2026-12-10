"""The Planner: the top-level object that holds all of a student's courses."""

from .course import Course
from .errors import NotFoundError


class Planner:
    """Everything StudyFlow knows about one student. Storage saves and loads this."""

    def __init__(self):
        self._courses = []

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

    def to_dict(self):
        return {"courses": [c.to_dict() for c in self._courses]}

    @classmethod
    def from_dict(cls, data):
        planner = cls()
        for course_data in data["courses"]:
            planner.add_course(Course.from_dict(course_data))
        return planner
