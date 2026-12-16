"""A course and the graded work inside it."""

import uuid

from .assessments import Assessment
from .errors import NotFoundError, ValidationError
from .validation import require_text


class Course:
    """A course such as "BIT223 Object Oriented Programming I".

    Composition: a Course owns its Assessments. They are created for this
    course, stored in its private list, and deleted along with it.
    """

    def __init__(self, code, name, course_id=None):
        self.code = code
        self.name = name
        self._id = course_id or uuid.uuid4().hex[:8]
        self._assessments = []

    @property
    def id(self):
        return self._id

    @property
    def code(self):
        return self._code

    @code.setter
    def code(self, value):
        self._code = require_text(value, "Course code").upper()

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        self._name = require_text(value, "Course name")

    @property
    def assessments(self):
        # A copy, so outside code can't add to the list without the weight check.
        return list(self._assessments)

    def add_assessments(self, *assessments):
        """Variable-length arguments: add one assessment or several at once.

        All or nothing: if the new total weight would pass 100%, none are added.
        """
        self._check_total(self.total_weight() + sum(a.weight for a in assessments))
        self._assessments.extend(assessments)

    def update_assessment(self, assessment_id, kind=None, **changes):
        """Change some of an assessment's details, e.g. update_assessment(id, weight=30).

        All or nothing: a new object is built from the old one's saved data plus the
        changes, so its constructor checks every field before anything is replaced.
        Its id, mark and "done" stay the same. Pass a kind name, e.g. kind="Exam", to
        make it another kind: `changes` must then give every field that kind needs,
        as the edit form does. Returns the updated assessment.
        """
        old = self.get_assessment(assessment_id)
        data = old.to_dict()
        changing_kind = kind is not None and kind != old.kind
        if changing_kind:
            # The old kind's own fields (a venue, a panel...) may not fit the new
            # kind, so keep only what every kind has. The mark is added back below.
            data = {"kind": kind, "id": old.id, "completed": data["completed"]}
        data.update(changes)
        new = Assessment.from_dict(data)
        if changing_kind and old.is_graded and new.weight:  # a reading carries no mark
            new.record_score(old.score)
        self._check_total(self.total_weight() - old.weight + new.weight)
        # index() finds `old` by identity, because Assessment has no __eq__.
        self._assessments[self._assessments.index(old)] = new
        return new

    def _check_total(self, new_total):
        if new_total > 100:
            raise ValidationError(
                f"{self._code} would add up to {new_total:g}%; the limit is 100%.")

    def get_assessment(self, assessment_id):
        for assessment in self._assessments:
            if assessment.id == assessment_id:
                return assessment
        raise NotFoundError(f"No assessment with id {assessment_id} in {self._code}.")

    def remove_assessment(self, assessment_id):
        self._assessments.remove(self.get_assessment(assessment_id))

    # ---- Grade calculations ----

    def upcoming(self, today=None):
        """Unfinished work, earliest first (sorted() uses Assessment.__lt__)."""
        return sorted(a for a in self._assessments if not a.is_done(today))

    def total_weight(self):
        return sum(a.weight for a in self._assessments)

    def graded_weight(self):
        return sum(a.weight for a in self._assessments if a.is_graded)

    def current_grade(self):
        """Weighted average of the graded work so far, in percent.

        Example: 80% on a 20% assignment and 60% on a 30% exam gives
        (80*20 + 60*30) / (20 + 30) = 68%. None if nothing is graded yet.
        """
        graded = [a for a in self._assessments if a.is_graded]
        if not graded:
            return None
        points = sum(a.score * a.weight for a in graded)
        return points / self.graded_weight()

    def remaining_hours(self, today=None):
        return sum(a.estimated_hours for a in self._assessments if not a.is_done(today))

    # ---- Saving and loading ----

    def to_dict(self):
        return {
            "id": self._id,
            "code": self._code,
            "name": self._name,
            "assessments": [a.to_dict() for a in self._assessments],
        }

    @classmethod
    def from_dict(cls, data):
        """Alternative constructor: build a Course from saved data."""
        course = cls(data["code"], data["name"], course_id=data["id"])
        course.add_assessments(*(Assessment.from_dict(a) for a in data["assessments"]))
        return course

    def __len__(self):
        """Operator overloading: len(course) is its number of assessments."""
        return len(self._assessments)

    def __str__(self):
        return f"{self._code} {self._name}"

    def __repr__(self):
        return f"Course(id={self._id!r}, code={self._code!r})"
