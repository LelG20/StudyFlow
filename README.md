# StudyFlow
Keep track of all your assignments and their weight on your grade.

A Python web app (Flask) built for BIT223 Object Oriented Programming I.

## Run it locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app app run --debug
```

Then open http://127.0.0.1:5000. Data is saved to `data/studyflow.json`.

## Run the tests

```bash
python -m unittest -v
```

## Code layout

| File | What it holds |
|---|---|
| `studyflow/assessments.py` | `Assessment` (abstract) and its subclasses `Assignment`, `Exam`, `Quiz` |
| `studyflow/course.py` | `Course`, which owns its assessments and works out the weighted grade |
| `studyflow/planner.py` | `Planner`, the top-level object holding all courses and the weekly timetable |
| `studyflow/schedule.py` | `TimeSlot` (abstract) → `WeeklySlot` → `ClassSession`, `Commitment`; `StudyBlock`; and the `Scheduler` that builds the study plan |
| `studyflow/reminders.py` | `Reminder` (abstract) → `OverdueReminder`, `DueSoonReminder`, `StudyReminder`; and the `Dashboard` that collects them |
| `studyflow/storage.py` | `Storage` (abstract) and `JsonStorage` |
| `studyflow/validation.py` | Shared input checks |
| `studyflow/errors.py` | Custom exceptions |
| `app.py` | Flask routes (web pages) |
| `templates/` | HTML pages |
| `tests/` | `unittest` tests |
