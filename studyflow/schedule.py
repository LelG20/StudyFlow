"""Weekly timetable and the study plan built around it."""

import math
import uuid
from abc import ABC, abstractmethod
from datetime import time, timedelta

from . import clock
from .errors import ValidationError
from .validation import require_number, require_text, require_time

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _minutes(t):
    """09:30 -> 570. Times are easier to add and compare as minutes."""
    return t.hour * 60 + t.minute


def _to_time(minutes):
    return time(minutes // 60, minutes % 60)


class TimeSlot(ABC):
    """A stretch of time on one day of the week. Abstract parent of
    ClassSession, Commitment and StudyBlock."""

    def __init__(self, day, start, end):
        day = require_number(day, "Day", minimum=0, maximum=6)
        if day != int(day):
            raise ValidationError("Day must be a whole number from 0 (Monday) to 6 (Sunday).")
        start = require_time(start, "Start time")
        end = require_time(end, "End time")
        if end <= start:
            raise ValidationError("End time must be after the start time.")
        self._day = int(day)
        self._start = start
        self._end = end

    @abstractmethod
    def label(self):
        """Text shown on the timetable. Each subclass words it differently."""

    @property
    def kind(self):
        return type(self).__name__

    @property
    def day(self):
        return self._day

    @property
    def day_name(self):
        return DAY_NAMES[self._day]

    @property
    def start(self):
        return self._start

    @property
    def end(self):
        return self._end

    @property
    def duration_hours(self):
        return (_minutes(self._end) - _minutes(self._start)) / 60

    def overlaps(self, other):
        return (self._day == other.day
                and self._start < other.end and other.start < self._end)

    def __str__(self):
        return f"{self.label()} ({self.day_name} {self._start:%H:%M}-{self._end:%H:%M})"


class WeeklySlot(TimeSlot):
    """Busy time that repeats every week and is saved: a class or a commitment."""

    def __init__(self, day, start, end, name, slot_id=None):
        super().__init__(day, start, end)  # the parent checks day and times
        self._name = require_text(name, "Name")
        self._id = slot_id or uuid.uuid4().hex[:8]

    @property
    def id(self):
        return self._id

    @property
    def name(self):
        return self._name

    def to_dict(self):
        return {"kind": self.kind, "id": self._id, "day": self._day,
                "start": self._start.strftime("%H:%M"),
                "end": self._end.strftime("%H:%M"), "name": self._name}

    @staticmethod
    def from_dict(data):
        cls = WEEKLY_SLOT_KINDS[data["kind"]]
        return cls(data["day"], data["start"], data["end"], data["name"],
                   slot_id=data["id"])


class ClassSession(WeeklySlot):
    """A timetabled class. `name` is the course code, e.g. BIT223."""

    def label(self):
        return f"{self._name} class"


class Commitment(WeeklySlot):
    """Any other regular busy time: work, church, sport..."""

    def label(self):
        return self._name


class StudyBlock(TimeSlot):
    """A planned study session on a real date, for one assessment.

    Aggregation: the block points to an Assessment but doesn't own it.
    Blocks are rebuilt by the Scheduler each time, so they are never saved.
    """

    def __init__(self, on_date, start, end, assessment):
        super().__init__(on_date.weekday(), start, end)  # weekday from the date
        self._date = on_date
        self._assessment = assessment

    @property
    def date(self):
        return self._date

    @property
    def assessment(self):
        return self._assessment

    def label(self):
        return f"Study: {self._assessment.title}"


class SittingSlot(TimeSlot):
    """The time an exam or physical CAT is sat. Study is never planned over it.

    Built from a Sitting that has times, and rebuilt each time like StudyBlock.
    """

    def __init__(self, sitting):
        super().__init__(sitting.date.weekday(), sitting.start, sitting.end)
        self._date = sitting.date
        self._assessment = sitting

    @property
    def date(self):
        return self._date

    @property
    def assessment(self):
        return self._assessment

    def label(self):
        return f"{self._assessment.display_name}: {self._assessment.title}"


WEEKLY_SLOT_KINDS = {cls.__name__: cls for cls in (ClassSession, Commitment)}


class Scheduler:
    """Places study blocks in the free time before each deadline.

    Rules, in order:
    1. Work with the earliest due date is planned first.
    2. Study happens between day_start and day_end, outside classes, commitments
       and the times exams and physical CATs are sat.
    3. Each assessment gets at most one session a day, of up to daily_limit_hours,
       so work is spread out. It must be finished the day before it is due.
       Today, nothing is planned before the current time (rounded up to 15 minutes).
    4. Each session goes in the day's longest free gap; gaps under 30 minutes are skipped.
    Whatever doesn't fit becomes a warning.
    """

    MIN_BLOCK_MINUTES = 30

    def __init__(self, planner, day_start=time(8, 0), day_end=time(21, 0),
                 daily_limit_hours=3):
        self._planner = planner
        self._day_start = _minutes(day_start)
        self._day_end = _minutes(day_end)
        self._daily_limit = round(daily_limit_hours * 60)

    def build(self, now=None):
        """Return (study blocks sorted by time, list of warning messages).

        `now` is a datetime; it defaults to the current local time.
        """
        now = now or clock.now()
        today = now.date()
        # 14:07 -> 14:15: the earliest a session can start today.
        start_today = math.ceil((now.hour * 60 + now.minute) / 15) * 15
        blocks = []
        warnings = []
        work = [a for a in self._planner.all_assessments()
                if not a.is_done(today) and a.date >= today]
        # shortcut: plans the full estimate from today and ignores hours already studied; add a "hours done" field if users want that.
        for assessment in sorted(work):  # earliest first, using Assessment.__lt__
            remaining = round(assessment.estimated_hours * 60)
            day = assessment.first_work_day(today)  # a take-home exam waits for its paper
            while remaining > 0 and day < assessment.date:
                not_before = start_today if day == today else 0
                gap = self._longest_free_gap(day, blocks, not_before)
                if gap:
                    start, end = gap
                    length = min(remaining, self._daily_limit, end - start)
                    blocks.append(StudyBlock(day, _to_time(start),
                                             _to_time(start + length), assessment))
                    remaining -= length
                day += timedelta(days=1)
            if remaining > 0:
                warnings.append(
                    f"{assessment.title}: {remaining / 60:g} of "
                    f"{assessment.estimated_hours:g} hours don't fit before "
                    f"{assessment.date:%a %d %b}.")
        blocks.sort(key=lambda b: (b.date, b.start))
        return blocks, warnings

    def sittings(self, today=None):
        """A SittingSlot for each exam or physical CAT with times, from today on."""
        today = today or clock.today()
        return [SittingSlot(a) for a in self._planner.all_assessments()
                if not a.has_deadline and a.start and a.date >= today]

    def _longest_free_gap(self, day, blocks, not_before=0):
        """Longest free (start, end) in minutes on `day`, starting no earlier than
        `not_before`, or None if every gap is under 30 minutes. A tie goes to the
        earlier gap."""
        busy = [s for s in self._planner.slots if s.day == day.weekday()]
        busy += [b for b in blocks if b.date == day]
        busy += [s for s in self.sittings(day) if s.date == day]  # exams on this day
        gaps = []
        cursor = max(self._day_start, not_before)
        for slot in sorted(busy, key=lambda s: s.start):
            gaps.append((cursor, min(_minutes(slot.start), self._day_end)))
            cursor = max(cursor, _minutes(slot.end))
        gaps.append((cursor, self._day_end))
        gaps = [(start, end) for start, end in gaps if end - start >= self.MIN_BLOCK_MINUTES]
        return max(gaps, key=lambda gap: gap[1] - gap[0], default=None)
