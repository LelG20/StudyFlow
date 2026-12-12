"""StudyFlow web app. Routes stay thin: read the form, call the model, save.

Run locally:  flask --app app run --debug
"""

import os

from flask import Flask, abort, flash, redirect, render_template, request, url_for

from studyflow import clock
from studyflow.assessments import ASSESSMENT_KINDS
from studyflow.course import Course
from studyflow.errors import NotFoundError, StudyFlowError
from studyflow.reminders import Dashboard
from studyflow.schedule import DAY_NAMES, WEEKLY_SLOT_KINDS, Scheduler
from studyflow.storage import JsonStorage, PostgresStorage

app = Flask(__name__)
# shortcut: fixed fallback key only signs flash messages; set SECRET_KEY if login is ever added.
app.secret_key = os.environ.get("SECRET_KEY", "studyflow-dev")


@app.template_filter("hours")
def hours(value):
    """2 -> "2 hours", 1 -> "1 hour", 1.5 -> "1.5 hours"."""
    return f"{value:g} hour" if value == 1 else f"{value:g} hours"


def assessment_fields(form, kind):
    """The add and edit forms' fields, as keyword arguments for the kind's constructor."""
    # A reading assignment's form has no weight field, so it defaults to 0.
    fields = {"title": form["title"], "date": form["date"],
              "weight": form.get("weight", 0), "estimated_hours": form["estimated_hours"]}
    if not kind.has_deadline:  # exams and physical CATs also have times and a venue
        fields.update(start=form["start"], end=form["end"], venue=form.get("venue", ""))
    return fields


def get_storage():
    """Postgres when DATABASE_URL is set (on Vercel), otherwise a local JSON file.
    The routes don't care which: both are a Storage with the same methods."""
    if os.environ.get("DATABASE_URL"):
        return PostgresStorage(os.environ["DATABASE_URL"])
    return JsonStorage(os.environ.get("STUDYFLOW_DATA", "data/studyflow.json"))


@app.errorhandler(NotFoundError)
def not_found(error):
    return render_template("error.html", message=str(error)), 404


@app.errorhandler(StudyFlowError)
def user_error(error):
    # Bad input: show the message and send the user back to the page they were on.
    flash(str(error), "error")
    return redirect(request.referrer or url_for("index"))


@app.get("/")
def index():
    planner = get_storage().load()
    return render_template("index.html", planner=planner, dashboard=Dashboard(planner))


@app.post("/courses")
def add_course():
    with get_storage() as planner:
        course = planner.add_course(Course(request.form["code"], request.form["name"]))
    return redirect(url_for("course_page", course_id=course.id))


@app.post("/courses/<course_id>/delete")
def delete_course(course_id):
    with get_storage() as planner:
        planner.remove_course(course_id)
    return redirect(url_for("index"))


@app.get("/courses/<course_id>")
def course_page(course_id):
    course = get_storage().load().get_course(course_id)
    # Which "add" form to show, e.g. ?add=PhysicalCAT. Each kind has its own form.
    adding = request.args.get("add", "GradedAssignment")
    if adding not in ASSESSMENT_KINDS:
        adding = "GradedAssignment"
    return render_template("course.html", course=course, adding=adding)


@app.post("/courses/<course_id>/assessments")
def add_assessment(course_id):
    form = request.form
    kind = ASSESSMENT_KINDS.get(form["kind"])
    if kind is None:
        abort(400)
    with get_storage() as planner:
        assessment = kind(**assessment_fields(form, kind))
        planner.get_course(course_id).add_assessments(assessment)
    return redirect(url_for("course_page", course_id=course_id, add=kind.__name__))


@app.get("/courses/<course_id>/assessments/<assessment_id>/edit")
def edit_assessment_page(course_id, assessment_id):
    course = get_storage().load().get_course(course_id)
    return render_template("edit_assessment.html", course=course,
                           a=course.get_assessment(assessment_id))


@app.post("/courses/<course_id>/assessments/<assessment_id>/edit")
def edit_assessment(course_id, assessment_id):
    form = request.form
    with get_storage() as planner:
        course = planner.get_course(course_id)
        kind = type(course.get_assessment(assessment_id))
        assessment = course.update_assessment(assessment_id, **assessment_fields(form, kind))
        if form.get("score"):  # left blank: keep the mark as it is
            assessment.record_score(form["score"], form.get("out_of") or 100)
    return redirect(url_for("course_page", course_id=course_id))


@app.post("/courses/<course_id>/assessments/<assessment_id>/score")
def record_score(course_id, assessment_id):
    with get_storage() as planner:
        assessment = planner.get_course(course_id).get_assessment(assessment_id)
        assessment.record_score(request.form["score"], request.form.get("out_of") or 100)
    return redirect(url_for("course_page", course_id=course_id))


@app.post("/courses/<course_id>/assessments/<assessment_id>/complete")
def complete_assessment(course_id, assessment_id):
    with get_storage() as planner:
        planner.get_course(course_id).get_assessment(assessment_id).mark_completed()
    return redirect(url_for("course_page", course_id=course_id))


@app.post("/courses/<course_id>/assessments/<assessment_id>/delete")
def delete_assessment(course_id, assessment_id):
    with get_storage() as planner:
        planner.get_course(course_id).remove_assessment(assessment_id)
    return redirect(url_for("course_page", course_id=course_id))


@app.get("/schedule")
def schedule_page():
    planner = get_storage().load()
    scheduler = Scheduler(planner)
    blocks, warnings = scheduler.build()
    # Study blocks and exams share one agenda, in time order.
    agenda = sorted(blocks + scheduler.sittings(), key=lambda slot: (slot.date, slot.start))
    return render_template("schedule.html", planner=planner, agenda=agenda,
                           warnings=warnings, days=DAY_NAMES, today=clock.today())


@app.post("/schedule/slots")
def add_slot():
    form = request.form
    kind = WEEKLY_SLOT_KINDS.get(form["kind"])
    if kind is None:
        abort(400)
    with get_storage() as planner:
        planner.add_slot(kind(form["day"], form["start"], form["end"], form["name"]))
    return redirect(url_for("schedule_page"))


@app.post("/schedule/slots/<slot_id>/delete")
def delete_slot(slot_id):
    with get_storage() as planner:
        planner.remove_slot(slot_id)
    return redirect(url_for("schedule_page"))
