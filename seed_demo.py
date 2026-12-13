"""Fill StudyFlow with realistic demo data, dated around today.

    python seed_demo.py            # only if there is no data yet
    python seed_demo.py --replace  # wipe the current data first

It writes to the same storage the app uses: the local JSON file, or the
Postgres database when DATABASE_URL is set.
"""

import sys
from datetime import timedelta

from app import get_storage
from studyflow import clock
from studyflow.assessments import (Exam, GradedAssignment, OnlineCAT, OnlineProctoredExam,
                                   PhysicalCAT, ProjectPresentation, ReadingAssignment)
from studyflow.course import Course
from studyflow.planner import Planner
from studyflow.schedule import ClassSession, Commitment


def day(offset):
    """The date `offset` days from today, as text: day(-3) was three days ago."""
    return (clock.today() + timedelta(days=offset)).isoformat()


def build_demo():
    planner = Planner()

    oop = planner.add_course(Course("BIT223", "Object Oriented Programming I"))
    cat1 = OnlineCAT("CAT 1: Classes", day(-20), 5, 1)
    cat1.record_score(9, out_of=10)
    lab1 = GradedAssignment("Lab 1: Encapsulation", day(-12), 10, 4)
    lab1.record_score(42, out_of=50)
    oop.add_assessments(
        cat1, lab1,
        PhysicalCAT("CAT 2: Inheritance", day(1), 5, 2, start="10:00", end="11:00", venue="LT2"),
        ReadingAssignment("Read: Python ABCs chapter", day(2), 1.5),
        # This unit's final exam is a project presented to a panel.
        ProjectPresentation("Final project: StudyFlow", day(13), 70, 20, start="10:00",
                            end="10:30", venue="Lab 3", panel="Unit lecturer and two examiners"),
    )

    ds = planner.add_course(Course("BIT311", "Distributed Systems"))
    midterm = Exam("Midterm", day(-15), 25, 8, start="14:00", end="16:00", venue="LT4")
    midterm.record_score(68)
    ds.add_assessments(
        midterm,
        GradedAssignment("RPC lab report", day(-1), 15, 5),  # overdue: shows a red reminder
        GradedAssignment("Consensus essay", day(4), 20, 6),
        OnlineProctoredExam("Final exam", day(12), 40, 8, start="14:00", end="16:00",
                            platform="Moodle with Proctorio"),
    )

    db = planner.add_course(Course("BIT214", "Database Systems"))
    db.add_assessments(GradedAssignment("ER diagram", day(3), 15, 3),
                       OnlineCAT("SQL CAT", day(9), 20, 4),
                       Exam("Final exam", day(16), 40, 12, start="09:00", end="12:00",
                            venue="Main Hall"))

    # Weekly timetable: day 0 is Monday.
    for weekday in (0, 2):
        planner.add_slot(ClassSession(weekday, "08:00", "10:00", "BIT223"))
    for weekday in (1, 3):
        planner.add_slot(ClassSession(weekday, "11:00", "13:00", "BIT311"))
    planner.add_slot(ClassSession(4, "14:00", "16:00", "BIT214"))
    planner.add_slot(Commitment(2, "17:00", "19:00", "Football training"))
    planner.add_slot(Commitment(5, "09:00", "13:00", "Part-time job"))
    planner.add_slot(Commitment(6, "09:00", "12:00", "Church"))
    return planner


def main():
    storage = get_storage()
    if storage.load().courses and "--replace" not in sys.argv:
        print("There is already data. Run with --replace to wipe it and load the demo.")
        return 1
    storage.save(build_demo())
    print("Demo data saved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
