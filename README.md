# StudyFlow: deadline, workload and grade planner

A Python web app (Flask) that keeps a student's coursework, deadlines, grades and study plan in one place.

Final project for **BIT223 Object Oriented Programming I**, Africa International University (SCET).
Author: **Leon Gikonyo Muchunga** (251191BSIT).
Live demo: https://studyflow-one-ashen.vercel.app

## Problem

Students can forget or lose track of assignments for many reasons, including competing classes, work, personal responsibilities, and deadlines scattered across different places. Missed submissions and last-minute work can reduce assignment marks and, over time, lower overall course grades. Students may also struggle to protect realistic study time around their classes and other commitments.

## Objectives

1. **Track grades by weight.** Record each piece of work with its date, estimated effort, mark and percentage weight, and show each course's current weighted grade from the work marked so far.
2. **Remind before it's too late.** Warn about overdue work and work coming up soon, and prompt the student at the study sessions planned for today.
3. **Plan study around real life.** Take the weekly timetable (classes and other commitments) and exam times, place study sessions in the free time before each date, and flag work that won't fit.
4. **Show progress at a glance.** One dashboard with upcoming work, completed work, hours of work left and current course grades.
5. **Demonstrate object-oriented design.** Build all of the above from classes that show encapsulation, abstraction, inheritance, composition, polymorphism, overloading and object lifecycle (see [Where each OOP concept is](#where-each-oop-concept-is)).

## What it does

- **Courses and assessments.** Eight kinds of assessment, grouped by how they work:
  - Handed in by a due date: graded assignments, reading assignments (no weight, never marked), online CATs and dissertations (with a supervisor and word count).
  - Sat on a set day, with a start time, end time and venue: physical CATs, written exams, online proctored exams (with the platform you sit them on, in place of a venue) and project presentations (with the panel you present to). These are never "overdue"; they count as done once the day has passed.
  - On the page they are grouped as Assignment, CAT and Exam. The Exam tab offers all four kinds of final exam, each with its own form; switching between them doesn't reload the page.
  - A course's code and name can be changed on its page, and every assessment has an edit page (its details, its kind, and a mark to correct). Bad input changes nothing and shows a message.
- **Weighted grades.** Marks can be entered out of any total (e.g. 18/20). A course's weights can't add up to more than 100%.
- **Study schedule.** Earliest date first, inside 08:00–21:00, outside classes, commitments and exam times, at most 3 hours per piece of work per day, finished the day before it's due.
- **Planner pages.** Laid out like a paper planner: a sidebar with every course and its grade, and four views.
  - *Today*: today's classes, exams and study sessions, the week ahead, course grades, and a to-do panel with overdue and due-soon reminders, workload warnings, the next exam and recent marks.
  - *Upcoming*: the next 30 days, day by day. Tick work off as you hand it in.
  - *Calendar*: a month view, coloured by course, with the hours of study planned each day.
  - *Timetable*: the weekly classes and commitments, as a week grid.
- **Colour coding.** Each course has its own colour, carried by its tag and by everything tied to it: its classes on the timetable, its exams and CATs, and its study sessions. Each kind of assessment (assignment, reading, online CAT, physical CAT, and the exam kinds) has an outlined tag in its own colour, so it never looks like a course tag. A class is matched to its course by the course code.

## Screenshots

| Today | Upcoming | Calendar |
|---|---|---|
| ![Today](docs/screenshots/dashboard.png) | ![Upcoming](docs/screenshots/upcoming.png) | ![Calendar](docs/screenshots/calendar.png) |

| Course | Timetable |
|---|---|
| ![Course page](docs/screenshots/course.png) | ![Timetable](docs/screenshots/schedule.png) |

More in `docs/screenshots/`: each add form (`add-*.png`), the edit form (`edit.png`) and Today on a phone (`dashboard-mobile.png`).

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app app run --debug
```

Then open http://127.0.0.1:5000. Data is saved to `data/studyflow.json`.

### Demo data

```bash
python seed_demo.py            # only if there is no data yet
python seed_demo.py --replace  # wipe the current data and load the demo
```

This loads three courses, every kind of assessment except a dissertation (BIT223 ends in a project presentation, BIT311 in an online proctored exam, BIT214 in a written exam) and a weekly timetable, dated around today so the reminders and study plan always look current. It writes to the same storage as the app, so with `DATABASE_URL` set it fills the live database.

## Run the tests

```bash
python -m unittest -v
```

## Code layout

| File | What it holds |
|---|---|
| `studyflow/assessments.py` | `Assessment` (abstract), split into `Coursework` (handed in by a due date: `GradedAssignment`, `ReadingAssignment`, `OnlineCAT`, `Dissertation`) and `Sitting` (sat on a day: `PhysicalCAT`, `Exam`, `OnlineProctoredExam`, `ProjectPresentation`) |
| `studyflow/course.py` | `Course`, which owns its assessments and works out the weighted grade |
| `studyflow/planner.py` | `Planner`, the top-level object holding all courses and the weekly timetable |
| `studyflow/schedule.py` | `TimeSlot` (abstract) → `WeeklySlot` → `ClassSession`, `Commitment`; `StudyBlock`; `SittingSlot`; and the `Scheduler` that builds the study plan |
| `studyflow/reminders.py` | `Reminder` (abstract) → `OverdueReminder`, `DueSoonReminder`, `StudyReminder`; and the `Dashboard` that collects them |
| `studyflow/storage.py` | `Storage` (abstract) → `JsonStorage`, `PostgresStorage` |
| `studyflow/clock.py` | "Now" and "today" in the student's timezone (Nairobi by default) |
| `studyflow/validation.py` | Shared input checks |
| `studyflow/errors.py` | Custom exceptions |
| `app.py` | Flask routes (web pages) |
| `seed_demo.py` | Loads the demo data |
| `templates/` | HTML pages (`base.html` is the planner frame: sidebar, page and to-do panel) |
| `static/fonts/` | Instrument Sans and Instrument Serif (SIL Open Font License) |
| `tests/` | `unittest` tests |
| `docs/uml.mmd` | UML class diagram (Mermaid source); `uml.png`/`uml.svg` are the rendered diagram, `uml-overview.png` shows classes and relationships only |
| `docs/StudyFlow-presentation.pptx` | The 10-slide presentation, with speaker notes on every slide |

## Where each OOP concept is

| Concept | Where to look |
|---|---|
| Classes and interacting objects | `Dashboard` asks the `Scheduler` for a plan; the `Scheduler` reads the `Planner`, which holds `Course`s, which hold `Assessment`s |
| Encapsulation | Private attributes (`_weight`, `_date`, …) changed only through properties with validating setters, e.g. `Assessment.weight`. `id` has no setter. `Course.assessments` returns a copy, so the 100% weight cap in `Course.add_assessments` can't be bypassed |
| Abstraction | Abstract base classes `Assessment`, `Coursework`, `Sitting`, `TimeSlot`, `Reminder`, `Storage`, with abstract methods such as `reminder_days()`, `when()`, `label()`, `message()`, `load()`, `save()` |
| Inheritance and `super()` | Three levels: `Assessment` → `Sitting` → `ProjectPresentation`, `TimeSlot` → `WeeklySlot` → `ClassSession`. `super()` in `Sitting.__init__`, `Sitting.is_done`, `Sitting.to_dict`, `ProjectPresentation.details` (adds the panel to `Sitting`'s time and venue), `OnlineProctoredExam.details` (adds the platform to `Sitting`'s time), `ReadingAssignment.__init__`, `WeeklySlot.__init__`, `StudyBlock.__init__`, `SittingSlot.__init__`, `StudyReminder.__init__` |
| Composition and aggregation | A `Planner` owns its `Course`s and `WeeklySlot`s; a `Course` owns its `Assessment`s. A `StudyBlock`, `SittingSlot` or `Reminder` only points to an `Assessment` it doesn't own |
| Polymorphism and overriding | `reminder_days()` differs by kind; `details()` gives a sitting's time and venue, a presentation's panel, an online proctored exam's platform or a dissertation's word count, and the pages just call it; `when()` says "due tomorrow" for coursework and "tomorrow" for a sitting; `Sitting.is_done()`; `label()` across the `TimeSlot` family; `message()` across the `Reminder` family; `load()`/`save()` in `JsonStorage` vs `PostgresStorage`; `ReadingAssignment` overrides `record_score()` and `_check_weight()` |
| Overloading, the Python way | Default arguments: `record_score(score, out_of=100)`, `days_until(today=None)`. `*args`: `Course.add_assessments(*assessments)`. `**kwargs`: the constructors of `Sitting`, `ReadingAssignment` and the exam kinds, so `ProjectPresentation` passes the times and venue up to `Sitting` without listing them. Each kind's `extra_fields` names the form fields it needs, so the web form reads them without knowing the kind. Operators: `Assessment.__lt__` (so `sorted(work)` puts the earliest first) and `Course.__len__` |
| Constructors and lifecycle | `__init__` in every class; alternative constructors `from_dict()`; `__str__`/`__repr__`; the context manager `with storage as planner:` (`Storage.__enter__`/`__exit__`) loads on entry and saves on exit only if nothing went wrong |
| Error handling | Custom exceptions in `errors.py`; input checks in `validation.py`; `app.py` turns them into a flash message or a 404 page; a corrupt save file raises `StorageError` instead of being replaced with empty data, and `JsonStorage` writes through a temporary file so a crash can't leave half a file |
| Testing | `unittest` suite in `tests/`. `test_uml.py` fails if the UML diagram falls out of step with the code; `test_demo.py` checks the demo data still loads |

## UML diagram

`docs/uml.mmd` is the source. `tests/test_uml.py` fails if a class or public method in the code is missing from it, so update the diagram whenever you change a class. To re-render the image:

```bash
npx -p @mermaid-js/mermaid-cli mmdc -i docs/uml.mmd -o docs/uml.png -s 3 -b white
```

## Deployment

Live at https://studyflow-one-ashen.vercel.app (Vercel project `studyflow`, personal account).

- On Vercel the app saves to a Neon Postgres database (`PostgresStorage`), because Vercel doesn't keep files between requests. Locally, with no `DATABASE_URL`, it saves to a JSON file (`JsonStorage`).
- Vercel settings: framework preset **Flask**; environment variables `DATABASE_URL` and `SECRET_KEY` (both sensitive, production only). Python version comes from `.python-version`.
- Redeploy from this folder: `vercel deploy --prod`
- The app's "today" is Nairobi time. Set `STUDYFLOW_TIMEZONE` (e.g. `Europe/London`) to change it.

To run the Postgres tests locally, point `TEST_DATABASE_URL` at a throwaway database; without it they are skipped.

## Use of AI

StudyFlow was built with the help of Claude Code, an AI coding assistant made by Anthropic.

- **Leon** wrote the concept note and set the requirements and product decisions: a web app hosted on Vercel, single user with no login, the kinds of assessment (graded and reading assignments, online and physical CATs, and written exams, project presentations to a panel, online proctored exams and dissertations), and exam times and venues.
- **Claude** proposed the technical design where Leon left the choice open (the storage classes, in-app reminders, `unittest`), and wrote the code, tests and documentation, explaining the object-oriented reasoning behind each choice.

Leon is responsible for understanding, explaining and defending every part of the code.
