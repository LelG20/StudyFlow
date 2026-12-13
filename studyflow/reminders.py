"""Reminders shown on the dashboard, worked out fresh on every page load."""

import calendar
from abc import ABC, abstractmethod
from datetime import time, timedelta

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
    """Everything the home page shows, worked out from the Planner at one moment.

    The study plan is built once here and shared by every method below.
    """

    def __init__(self, planner, now=None):
        self._planner = planner
        self._now = now or clock.now()
        self._today = self._now.date()
        scheduler = Scheduler(planner)
        self._blocks, self._warnings = scheduler.build(self._now)
        self._sittings = scheduler.sittings(self._today)

    @property
    def now(self):
        return self._now

    def _work(self):
        """Every (course, assessment) pair, earliest first (sorted by Assessment.__lt__)."""
        pairs = [(course, a) for course in self._planner.courses for a in course.assessments]
        return sorted(pairs, key=lambda pair: pair[1])

    @property
    def warnings(self):
        """Work that won't fit before its deadline, from the Scheduler."""
        return list(self._warnings)

    def progress(self):
        """(done, total) across all courses. An exam counts as done once it has been sat."""
        work = self._planner.all_assessments()
        return sum(1 for a in work if a.is_done(self._today)), len(work)

    def average_grade(self):
        """The mean of the courses' current grades, or None if nothing is marked yet."""
        grades = [c.current_grade() for c in self._planner.courses]
        grades = [g for g in grades if g is not None]
        return sum(grades) / len(grades) if grades else None

    def next_sitting(self):
        """(course, assessment) for the next exam or physical CAT not yet sat, or None."""
        for course, a in self._work():
            if not a.has_deadline and not a.is_done(self._today):
                return course, a
        return None

    def today(self):
        """Today's calendar in time order: timetabled classes and commitments, exams
        being sat, and planned study. All are TimeSlots, so each shows itself with label()."""
        slots = [s for s in self._planner.slots if s.day == self._today.weekday()]
        slots += [s for s in self._sittings if s.date == self._today]
        slots += [b for b in self._blocks if b.date == self._today]
        return sorted(slots, key=lambda s: s.start)

    def week(self, days=7):
        """One (date, hours of study planned, [(course, assessment) on that day]) per day."""
        work = [(c, a) for c, a in self._work() if not a.is_done(self._today)]
        result = []
        for offset in range(days):
            day = self._today + timedelta(days=offset)
            hours = sum(b.duration_hours for b in self._blocks if b.date == day)
            result.append((day, hours, [(c, a) for c, a in work if a.date == day]))
        return result

    def upcoming(self, limit=8):
        """The next unfinished work from today on, earliest first, as (course, assessment)."""
        pairs = [(c, a) for c, a in self._work()
                 if not a.is_done(self._today) and a.date >= self._today]
        return pairs[:limit]

    def agenda(self, days=30):
        """The next `days` days, leaving out empty ones: [(date, [(course, item)])].

        An item is an Assessment (work due, or an exam or physical CAT being sat)
        or a StudyBlock. Work due comes first on each day, as it has no time;
        exams and study follow in time order.
        """
        work = self._work()
        course_of = {a.id: course for course, a in work}
        result = []
        for offset in range(days):
            day = self._today + timedelta(days=offset)
            due = [(c, a) for c, a in work if a.date == day and a.has_deadline]
            timed = [(c, a) for c, a in work if a.date == day and not a.has_deadline]
            timed += [(course_of[b.assessment.id], b) for b in self._blocks if b.date == day]
            # An exam saved without times (older data) has start None: put it first.
            timed.sort(key=lambda pair: pair[1].start or time.min)
            if due or timed:
                result.append((day, due + timed))
        return result

    def month(self, year, month):
        """One month as calendar weeks, Monday first: [[(date, [(course, a)], study hours)]].
        The first and last weeks are filled with days from the months either side."""
        work = self._work()
        weeks = []
        for week in calendar.Calendar().monthdatescalendar(year, month):
            weeks.append([(day, [(c, a) for c, a in work if a.date == day],
                           sum(b.duration_hours for b in self._blocks if b.date == day))
                          for day in week])
        return weeks

    def recent_marks(self, limit=5):
        """Marked work, most recent first, as (course, assessment)."""
        marked = [(c, a) for c, a in self._work() if a.is_graded]
        return marked[::-1][:limit]

    def reminders(self):
        """Overdue first, then due soon (both earliest date first), then today's study."""
        overdue, due_soon, study = [], [], []
        course_of = {}
        for course, assessment in self._work():
            course_of[assessment.id] = course
            if assessment.is_overdue(self._today):
                overdue.append(OverdueReminder(assessment, course))
            elif assessment.is_due_soon(self._today):
                due_soon.append(DueSoonReminder(assessment, course))
        for block in self._blocks:
            if block.date == self._today:
                study.append(StudyReminder(block, course_of[block.assessment.id]))
        return overdue + due_soon + study
