"""StudyFlow web app. Routes stay thin: read the form, call the model, save.

Run locally:  flask --app app run --debug
"""

import os
from datetime import date, timedelta

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

from studyflow import clock
from studyflow.assessments import ASSESSMENT_KINDS
from studyflow.course import Course
from studyflow.errors import NotFoundError, StudyFlowError
from studyflow.reminders import Dashboard
from studyflow.schedule import DAY_NAMES, WEEKLY_SLOT_KINDS
from studyflow.storage import JsonStorage, PostgresStorage

app = Flask(__name__)
# shortcut: fixed fallback key only signs flash messages; set SECRET_KEY if login is ever added.
app.secret_key = os.environ.get("SECRET_KEY", "studyflow-dev")


# One colour per course, given out in a fixed order (checked for colour-blind separation).
COURSE_COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]


@app.context_processor
def page_helpers():
    """Values every template can use, such as the sidebar's course colours."""
    def course_colour(course):
        # shortcut: colours repeat after 7 courses; add more if students take more at once.
        return COURSE_COLOURS[g.planner.courses.index(course) % len(COURSE_COLOURS)]
    return {"today": clock.today(), "course_colour": course_colour}


@app.template_filter("hours")
def hours(value):
    """2 -> "2 hours", 1 -> "1 hour", 1.5 -> "1.5 hours"."""
    return f"{value:g} hour" if value == 1 else f"{value:g} hours"


@app.template_filter("duration")
def duration(value):
    """Hours as a short length of time: 4.75 -> "4h 45m", 2 -> "2h", 0.5 -> "30m"."""
    hours, minutes = divmod(round(value * 60), 60)
    if hours and minutes:
        return f"{hours}h {minutes}m"
    return f"{hours}h" if hours else f"{minutes}m"


def assessment_fields(form, kind):
    """The add and edit forms' fields, as keyword arguments for the kind's constructor."""
    # A reading assignment's form has no weight field, so it defaults to 0.
    fields = {"title": form["title"], "date": form["date"],
              "weight": form.get("weight", 0), "estimated_hours": form["estimated_hours"]}
    # Each kind lists the extra fields it needs, e.g. a sitting's times and venue,
    # a presentation's panel or a dissertation's supervisor. Blank means not given.
    fields.update({name: form.get(name, "") for name in kind.extra_fields})
    return fields


def load_planner():
    """Load the saved planner. It is also kept in `g` so the sidebar can list the courses."""
    g.planner = get_storage().load()
    return g.planner


def back_to(default):
    """Redirect to the page a form was sent from (its `next` field) if that is a page
    of this site, otherwise to `default`. Checking stops links that send people elsewhere."""
    target = request.form.get("next", "")
    if target.startswith("/") and not target.startswith(("//", "/\\")):
        return redirect(target)
    return redirect(default)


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
    planner = load_planner()
    return render_template("index.html", planner=planner, dashboard=Dashboard(planner))


@app.get("/upcoming")
def upcoming_page():
    planner = load_planner()
    return render_template("upcoming.html", planner=planner, dashboard=Dashboard(planner))


@app.get("/calendar")
def calendar_page():
    planner = load_planner()
    # ?month=2026-12 picks the month; anything else shows this month.
    try:
        first = date.fromisoformat(request.args.get("month", "") + "-01")
    except ValueError:
        first = clock.today().replace(day=1)
    if not 2000 <= first.year <= 2100:
        first = clock.today().replace(day=1)
    previous = (first - timedelta(days=1)).replace(day=1)
    following = (first + timedelta(days=31)).replace(day=1)
    return render_template("calendar.html", first=first, previous=previous, following=following,
                           weeks=Dashboard(planner).month(first.year, first.month))


@app.post("/courses")
def add_course():
    with get_storage() as planner:
        course = planner.add_course(Course(request.form["code"], request.form["name"]))
    return redirect(url_for("course_page", course_id=course.id))


@app.post("/courses/<course_id>/edit")
def edit_course(course_id):
    with get_storage() as planner:
        course = planner.get_course(course_id)
        # The setters check both values. If either is bad, the error stops the
        # with-block before it saves, so nothing changes.
        course.code = request.form["code"]
        course.name = request.form["name"]
    return redirect(url_for("course_page", course_id=course_id))


@app.post("/courses/<course_id>/delete")
def delete_course(course_id):
    with get_storage() as planner:
        planner.remove_course(course_id)
    return redirect(url_for("index"))


@app.get("/courses/<course_id>")
def course_page(course_id):
    course = load_planner().get_course(course_id)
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
    course = load_planner().get_course(course_id)
    return render_template("edit_assessment.html", course=course,
                           a=course.get_assessment(assessment_id))


@app.post("/courses/<course_id>/assessments/<assessment_id>/edit")
def edit_assessment(course_id, assessment_id):
    form = request.form
    kind = ASSESSMENT_KINDS.get(form["kind"])  # the form's tabs can change the kind
    if kind is None:
        abort(400)
    with get_storage() as planner:
        course = planner.get_course(course_id)
        assessment = course.update_assessment(assessment_id, kind=kind.__name__,
                                              **assessment_fields(form, kind))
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
    return back_to(url_for("course_page", course_id=course_id))


@app.post("/courses/<course_id>/assessments/<assessment_id>/delete")
def delete_assessment(course_id, assessment_id):
    with get_storage() as planner:
        planner.get_course(course_id).remove_assessment(assessment_id)
    return redirect(url_for("course_page", course_id=course_id))


@app.get("/schedule")
def schedule_page():
    planner = load_planner()
    # The timetable runs 08:00-21:00, stretched if a class starts earlier or ends later.
    first_hour = min([8] + [slot.start.hour for slot in planner.slots])
    last_hour = max([21] + [slot.end.hour + (slot.end.minute > 0) for slot in planner.slots])
    return render_template("schedule.html", planner=planner, days=DAY_NAMES,
                           first_hour=first_hour, last_hour=last_hour)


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
