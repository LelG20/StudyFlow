"""Coursework and exams: the abstract Assessment class and its eight kinds.

The kinds are grouped by how they behave, not by what they're called:

    Assessment (abstract)
    ├── Coursework (abstract): finished on your own and handed in by a due date
    │   ├── GradedAssignment
    │   ├── ReadingAssignment   (carries no weight, never marked)
    │   ├── OnlineCAT
    │   └── Dissertation        (+ supervisor and word count)
    └── Sitting (abstract): sat on a set day, so it's never "due" or "overdue"
        ├── PhysicalCAT
        ├── Exam                (a written exam in a hall)
        ├── OnlineProctoredExam (sat online: a platform instead of a venue)
        └── ProjectPresentation (+ the panel you present to)

A physical CAT works like an exam, so it sits next to Exam, not next to OnlineCAT.
Likewise a dissertation is handed in by a date, so it is Coursework, even though
the web page lists it under "Exam". An online proctored exam is sat at a set time,
so it is a Sitting, even though it's done online.
"""

import uuid
from abc import ABC, abstractmethod

from . import clock
from .errors import ValidationError
from .validation import require_date, require_number, require_text, require_time


def relative_day(days):
    """0 -> "today", 1 -> "tomorrow", 5 -> "in 5 days", -3 -> "3 days ago"."""
    if days == 0:
        return "today"
    if days == 1:
        return "tomorrow"
    if days == -1:
        return "yesterday"
    if days > 1:
        return f"in {days} days"
    return f"{-days} days ago"


class Assessment(ABC):
    """One piece of work in a course.

    Abstract: you create one of the eight kinds above, never a plain Assessment.
    Attributes are private (leading underscore) and changed only through
    properties and methods, so the checks below can never be skipped.
    """

    display_name = "Assessment"  # the name shown on the page; each kind sets its own
    has_deadline = True          # handed in by a date (True) or sat on a day (False)
    extra_fields = ()            # form fields this kind asks for beyond the shared ones

    def __init__(self, title, date, weight, estimated_hours,
                 score=None, completed=False, assessment_id=None):
        # These assignments go through the property setters, so they are validated.
        self.title = title
        self.date = date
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
        """How many days before its date this kind of work needs attention."""

    @abstractmethod
    def when(self, today=None):
        """Its date in words, e.g. "due tomorrow" or "in 3 days"."""

    def details(self):
        """Extra facts shown next to the date: Sitting adds its time and venue."""
        return ""

    def is_done(self, today=None):
        """Finished, so it needs no more work. Sitting overrides this."""
        return self._completed

    def _check_weight(self, weight):
        """Called by the weight setter. ReadingAssignment overrides it."""
        if weight <= 0:
            raise ValidationError("Weight must be more than 0%.")

    # ---- Properties: controlled access to private data ----

    @property
    def id(self):
        return self._id  # read-only: no setter, so the id can't change

    @property
    def kind(self):
        return type(self).__name__  # the class name, e.g. "OnlineCAT"; used when saving

    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, value):
        self._title = require_text(value, "Title")

    @property
    def date(self):
        """The due date for coursework, or the day it's sat for a sitting."""
        return self._date

    @date.setter
    def date(self, value):
        self._date = require_date(value, "Date")

    @property
    def weight(self):
        """Share of the final course grade, in percent."""
        return self._weight

    @weight.setter
    def weight(self, value):
        weight = require_number(value, "Weight", minimum=0, maximum=100)
        self._check_weight(weight)  # the rest of the check depends on the subclass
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
        self._completed = True  # marked work is finished

    def mark_completed(self):
        self._completed = True

    def days_until(self, today=None):
        today = today or clock.today()
        return (self._date - today).days

    def is_overdue(self, today=None):
        # is_done() is dynamically bound: a Sitting counts as done once its day
        # has passed, so exams and physical CATs are never overdue.
        return not self.is_done(today) and self.days_until(today) < 0

    def is_due_soon(self, today=None):
        # Calls self.reminder_days(), so the answer depends on the subclass:
        # an OnlineCAT is "soon" at 2 days, an Exam at 7.
        days = self.days_until(today)
        return not self.is_done(today) and 0 <= days <= self.reminder_days()

    # ---- Saving and loading ----

    def to_dict(self):
        return {
            "kind": self.kind,
            "id": self._id,
            "title": self._title,
            "date": self._date.isoformat(),
            "weight": self._weight,
            "estimated_hours": self._estimated_hours,
            "score": self._score,
            "completed": self._completed,
        }

    @staticmethod
    def from_dict(data):
        """Rebuild the right subclass from saved data.

        Each class's constructor takes the same names its to_dict() writes, so the
        saved fields are passed straight in as keyword arguments.
        """
        fields = dict(data)
        kind = fields.pop("kind")
        fields["assessment_id"] = fields.pop("id")
        # Files saved before the kinds were split used "Assignment", "Quiz" and "due_date".
        kind = _OLD_KIND_NAMES.get(kind, kind)
        if "due_date" in fields:
            fields["date"] = fields.pop("due_date")
        return ASSESSMENT_KINDS[kind](**fields)

    # ---- Operator overloading ----

    def __lt__(self, other):
        """`a < b` means a comes first: earlier date, then title A-Z.
        This is what sorted() uses, so sorted(work) puts the earliest work first.
        No __eq__: two assessments on the same day are still different objects."""
        if not isinstance(other, Assessment):
            return NotImplemented  # Python then raises TypeError for e.g. exam < 5
        return (self._date, self._title) < (other._date, other._title)

    # ---- Readable text versions of the object ----

    def __str__(self):
        return f"{self.display_name}: {self._title} ({self._date}, {self._weight:g}%)"

    def __repr__(self):
        return f"{self.kind}(id={self._id!r}, title={self._title!r})"


class Coursework(Assessment):
    """Work you finish in your own time and hand in by a due date."""

    has_deadline = True

    def when(self, today=None):
        return "due " + relative_day(self.days_until(today))


class Sitting(Assessment):
    """Work you sit on a set day, like an exam. It isn't handed in, so it's
    never "due" or "overdue": once the day has passed, it's done.

    It also has a start and end time and a venue. They are optional only so
    data saved before they existed still loads; the web form asks for the times.
    """

    has_deadline = False
    extra_fields = ("start", "end", "venue")

    def __init__(self, title, date, weight, estimated_hours,
                 start=None, end=None, venue="", **kwargs):
        super().__init__(title, date, weight, estimated_hours, **kwargs)  # the shared fields
        if (start is None) != (end is None):
            raise ValidationError("Give both a start and an end time, or neither.")
        if start is not None:
            start, end = require_time(start, "Start"), require_time(end, "End")
            if end <= start:
                raise ValidationError("End time must be after the start time.")
        self._start = start
        self._end = end
        self._venue = str(venue or "").strip()

    @property
    def start(self):
        return self._start

    @property
    def end(self):
        return self._end

    @property
    def venue(self):
        return self._venue

    def when(self, today=None):
        return relative_day(self.days_until(today))

    def details(self):
        """e.g. "09:00–11:00 in LT2"."""
        parts = []
        if self._start:
            parts.append(f"{self._start:%H:%M}–{self._end:%H:%M}")
        if self._venue:
            parts.append(f"in {self._venue}")
        return " ".join(parts)

    def to_dict(self):
        data = super().to_dict()  # the parent saves the shared fields
        data["start"] = self._start.isoformat(timespec="minutes") if self._start else None
        data["end"] = self._end.isoformat(timespec="minutes") if self._end else None
        data["venue"] = self._venue
        return data

    def is_done(self, today=None):
        # Overrides Assessment.is_done(), then adds to the parent's answer.
        return super().is_done(today) or self.days_until(today) < 0


class GradedAssignment(Coursework):
    display_name = "Assignment"

    def reminder_days(self):
        return 3  # enough time to finish written work


class ReadingAssignment(Coursework):
    """Reading set for a class. It has a date and takes time, but no marks."""

    display_name = "Reading"

    def __init__(self, title, date, estimated_hours, weight=0, **kwargs):
        # No weight to ask for, so it comes last with a default of 0. It is still
        # accepted so saved data loads the same way as every other kind.
        super().__init__(title, date, weight, estimated_hours, **kwargs)

    def reminder_days(self):
        return 1  # read it the day before class

    def _check_weight(self, weight):
        if weight != 0:
            raise ValidationError("Reading assignments don't count toward your grade.")

    def record_score(self, score, out_of=100):
        raise ValidationError("Reading assignments aren't marked.")


class OnlineCAT(Coursework):
    display_name = "Online CAT"

    def reminder_days(self):
        return 2  # a short task, but it has to be submitted in time


class PhysicalCAT(Sitting):
    display_name = "Physical CAT"

    def reminder_days(self):
        return 3  # a few days of revision


class Exam(Sitting):
    """A written exam sat in a hall. (Still called Exam so saved data loads.)"""

    display_name = "Written exam"

    def reminder_days(self):
        return 7  # revision starts a week out


class OnlineProctoredExam(Sitting):
    """An exam sat online at a set time, watched through your webcam.
    You sit it wherever you are, so it has a platform instead of a venue."""

    display_name = "Online proctored exam"
    extra_fields = ("start", "end", "platform")  # Sitting's times, but no venue

    def __init__(self, title, date, weight, estimated_hours, platform="", **kwargs):
        super().__init__(title, date, weight, estimated_hours, **kwargs)  # times go to Sitting
        self._platform = str(platform or "").strip()

    @property
    def platform(self):
        """Where you log in to sit it, e.g. "Moodle with Proctorio"."""
        return self._platform

    def reminder_days(self):
        return 7  # revised for like a written exam

    def details(self):
        """Sitting's time, then where it's sat, e.g. "09:00–11:00 online via Moodle"."""
        where = (f"online via {self._platform}"
                 if self._platform else "online")
        time = super().details()  # Sitting's "14:00–16:00", or "" if no time is set
        return f"{time} {where}".strip()

    def to_dict(self):
        data = super().to_dict()
        data["platform"] = self._platform
        return data


class ProjectPresentation(Sitting):
    """A project you build during the unit, then present to a panel on a set day.
    Its hours are the project work, planned before the presentation."""

    display_name = "Project presentation"
    extra_fields = Sitting.extra_fields + ("panel",)  # everything a sitting asks for, plus the panel

    def __init__(self, title, date, weight, estimated_hours, panel="", **kwargs):
        super().__init__(title, date, weight, estimated_hours, **kwargs)  # times and venue go to Sitting
        self._panel = str(panel or "").strip()

    @property
    def panel(self):
        """Who you present to, e.g. "Dr Otieno, Ms Wanjiru"."""
        return self._panel

    def reminder_days(self):
        return 14  # a project needs weeks, not days

    def details(self):
        """Sitting's time and venue, plus the panel."""
        parts = [super().details()]
        if self._panel:
            parts.append(f"panel: {self._panel}")
        return " · ".join(part for part in parts if part)

    def to_dict(self):
        data = super().to_dict()
        data["panel"] = self._panel
        return data


class Dissertation(Coursework):
    """A long piece of research writing, handed in by a due date."""

    display_name = "Dissertation"
    extra_fields = ("supervisor", "word_count")

    def __init__(self, title, date, weight, estimated_hours,
                 supervisor="", word_count=None, **kwargs):
        super().__init__(title, date, weight, estimated_hours, **kwargs)
        self._supervisor = str(supervisor or "").strip()
        if word_count in (None, ""):  # optional: left blank on the form
            self._word_count = None
        else:
            self._word_count = int(require_number(word_count, "Word count", minimum=1))

    @property
    def supervisor(self):
        return self._supervisor

    @property
    def word_count(self):
        return self._word_count

    def reminder_days(self):
        return 14  # weeks of writing

    def details(self):
        """e.g. "10,000 words · supervisor: Dr Kamau"."""
        parts = []
        if self._word_count:
            parts.append(f"{self._word_count:,} words")
        if self._supervisor:
            parts.append(f"supervisor: {self._supervisor}")
        return " · ".join(parts)

    def to_dict(self):
        data = super().to_dict()
        data["supervisor"] = self._supervisor
        data["word_count"] = self._word_count
        return data


# Used by from_dict() and the web form to turn a kind name into its class.
ASSESSMENT_KINDS = {cls.__name__: cls for cls in
                    (GradedAssignment, ReadingAssignment, OnlineCAT, Dissertation,
                     PhysicalCAT, Exam, OnlineProctoredExam, ProjectPresentation)}
_OLD_KIND_NAMES = {"Assignment": "GradedAssignment", "Quiz": "OnlineCAT"}
