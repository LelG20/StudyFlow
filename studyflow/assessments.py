"""Graded coursework: the abstract Assessment class and its three kinds."""

import uuid
from abc import ABC, abstractmethod
from datetime import date

from .errors import ValidationError
from .validation import require_date, require_number, require_text


class Assessment(ABC):
    """One piece of graded work in a course.

    Abstract: you create an Assignment, Exam or Quiz, never a plain Assessment.
    Attributes are private (leading underscore) and changed only through
    properties and methods, so the checks below can never be skipped.
    """

    def __init__(self, title, due_date, weight, estimated_hours,
                 score=None, completed=False, assessment_id=None):
        # These assignments go through the property setters, so they are validated.
        self.title = title
        self.due_date = due_date
        self.weight = weight
        self.estimated_hours = estimated_hours
        self._id = assessment_id or uuid.uuid4().hex[:8]
        self._score = None
        self._completed = bool(completed)
        if score is not None:
            self.record_score(score)

    # ---- Polymorphism: each subclass gives its own answer ----

    @abstractmethod
    def reminder_days(self):
        """How many days before the due date this kind of work needs attention."""

    # ---- Properties: controlled access to private data ----

    @property
    def id(self):
        return self._id  # read-only: no setter, so the id can't change

    @property
    def kind(self):
        return type(self).__name__  # "Assignment", "Exam" or "Quiz"

    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, value):
        self._title = require_text(value, "Title")

    @property
    def due_date(self):
        return self._due_date

    @due_date.setter
    def due_date(self, value):
        self._due_date = require_date(value, "Due date")

    @property
    def weight(self):
        """Share of the final course grade, in percent."""
        return self._weight

    @weight.setter
    def weight(self, value):
        weight = require_number(value, "Weight", maximum=100)
        if weight <= 0:
            raise ValidationError("Weight must be more than 0%.")
        self._weight = weight

    @property
    def estimated_hours(self):
        return self._estimated_hours

    @estimated_hours.setter
    def estimated_hours(self, value):
        self._estimated_hours = require_number(value, "Estimated hours", minimum=0)

    @property
    def score(self):
        """Mark as a percentage, or None if not graded yet. Set it with record_score()."""
        return self._score

    @property
    def completed(self):
        return self._completed

    @property
    def is_graded(self):
        return self._score is not None

    # ---- Behaviour ----

    def record_score(self, score, out_of=100):
        """Save a mark. Default argument: record_score(72) means 72/100,
        record_score(18, 20) means 18 out of 20, stored as 90%."""
        out_of = require_number(out_of, "Out of")
        if out_of <= 0:
            raise ValidationError("Out of must be more than 0.")
        score = require_number(score, "Score", minimum=0, maximum=out_of)
        self._score = score / out_of * 100
        self._completed = True  # graded work has been handed in

    def mark_completed(self):
        self._completed = True

    def days_until_due(self, today=None):
        today = today or date.today()
        return (self._due_date - today).days

    def is_overdue(self, today=None):
        return not self._completed and self.days_until_due(today) < 0

    def is_due_soon(self, today=None):
        # Calls self.reminder_days(), so the answer depends on the subclass
        # (dynamic binding): a Quiz is "soon" at 1 day, an Exam at 7.
        days = self.days_until_due(today)
        return not self._completed and 0 <= days <= self.reminder_days()

    # ---- Saving and loading ----

    def to_dict(self):
        return {
            "kind": self.kind,
            "id": self._id,
            "title": self._title,
            "due_date": self._due_date.isoformat(),
            "weight": self._weight,
            "estimated_hours": self._estimated_hours,
            "score": self._score,
            "completed": self._completed,
        }

    @staticmethod
    def from_dict(data):
        """Rebuild the right subclass from saved data."""
        cls = ASSESSMENT_KINDS[data["kind"]]
        return cls(data["title"], data["due_date"], data["weight"],
                   data["estimated_hours"], score=data["score"],
                   completed=data["completed"], assessment_id=data["id"])

    # ---- Readable text versions of the object ----

    def __str__(self):
        return f"{self.kind}: {self._title} (due {self._due_date}, {self._weight:g}%)"

    def __repr__(self):
        return f"{self.kind}(id={self._id!r}, title={self._title!r})"


class Assignment(Assessment):
    def reminder_days(self):
        return 3  # enough time to finish written work


class Exam(Assessment):
    def reminder_days(self):
        return 7  # revision starts a week out


class Quiz(Assessment):
    def reminder_days(self):
        return 1  # a quick review the day before


# Used by from_dict() and the web form to turn a kind name into its class.
ASSESSMENT_KINDS = {cls.__name__: cls for cls in (Assignment, Exam, Quiz)}
