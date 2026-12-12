"""Reminders shown on the dashboard, worked out fresh on every page load."""

from abc import ABC, abstractmethod

from . import clock
from .schedule import Scheduler


def _days(n):
    return "1 day" if n == 1 else f"{n} days"


class Reminder(ABC):
    """Something the student should act on, about one assessment.

    Each subclass writes its own message() and sets `level`, which the page
    uses to pick a colour.
    """

    level = "info"

    def __init__(self, assessment, course):
        self._assessment = assessment
        self._course = course

    @property
    def assessment(self):
        return self._assessment

    @property
    def course(self):
        return self._course

    def name(self):
        return f"{self._course.code} {self._assessment.title}"

    @abstractmethod
    def message(self, today=None):
        """The sentence shown to the student."""

    def __str__(self):
        return self.message()


class OverdueReminder(Reminder):
    level = "overdue"

    def message(self, today=None):
        days_late = -self._assessment.days_until(today)
        return (f"{self.name()} is overdue by {_days(days_late)}. "
                f"Mark it done once you've handed it in.")


class DueSoonReminder(Reminder):
    """Coming up soon. The wording comes from the assessment's own when():
    "is due tomorrow" for coursework, "is tomorrow" for an exam."""

    level = "soon"

    def message(self, today=None):
        text = f"{self.name()} is {self._assessment.when(today)}"
        if self._assessment.days_until(today) > 1:
            text += f" ({self._assessment.date:%a %d %b})"
        details = self._assessment.details()  # an exam's time and venue, or ""
        if details:
            text += f", {details}"
        return text + "."


class StudyReminder(Reminder):
    """A checkpoint: a study session the Scheduler planned for today."""

    level = "study"

    def __init__(self, block, course):
        super().__init__(block.assessment, course)  # the parent stores assessment and course
        self._block = block

    def message(self, today=None):
        return (f"Study for {self.name()} today, "
                f"{self._block.start:%H:%M}–{self._block.end:%H:%M}.")


class Dashboard:
    """Collects today's reminders and workload warnings for the home page."""

    def __init__(self, planner, now=None):
        self._planner = planner
        now = now or clock.now()
        self._today = now.date()
        self._blocks, self._warnings = Scheduler(planner).build(now)

    @property
    def warnings(self):
        """Work that won't fit before its deadline, from the Scheduler."""
        return list(self._warnings)

    def progress(self):
        """(done, total) across all courses. An exam counts as done once it has been sat."""
        work = self._planner.all_assessments()
        return sum(1 for a in work if a.is_done(self._today)), len(work)

    def reminders(self):
        """Overdue first, then due soon (both earliest date first), then today's study."""
        overdue, due_soon, study = [], [], []
        course_of = {}
        pairs = [(course, a) for course in self._planner.courses for a in course.assessments]
        for course, assessment in sorted(pairs, key=lambda pair: pair[1]):  # by Assessment.__lt__
            course_of[assessment.id] = course
            if assessment.is_overdue(self._today):
                overdue.append(OverdueReminder(assessment, course))
            elif assessment.is_due_soon(self._today):
                due_soon.append(DueSoonReminder(assessment, course))
        for block in self._blocks:
            if block.date == self._today:
                study.append(StudyReminder(block, course_of[block.assessment.id]))
        return overdue + due_soon + study
