# StudyFlow
Keep track of all your assignments and their weight on your grade.

A Python web app (Flask) built for BIT223 Object Oriented Programming I.

## Screenshots

| Dashboard | Course | Study schedule |
|---|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Course page](docs/screenshots/course.png) | ![Study schedule](docs/screenshots/schedule.png) |

More in `docs/screenshots/`, including a phone-sized dashboard.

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
| `studyflow/assessments.py` | `Assessment` (abstract), split into `Coursework` (handed in by a due date: `GradedAssignment`, `ReadingAssignment`, `OnlineCAT`) and `Sitting` (sat on a day: `PhysicalCAT`, `Exam`) |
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
| `docs/uml.mmd` | UML class diagram (Mermaid source); `uml.png`/`uml.svg` are the rendered diagram, `uml-overview.png` shows classes and relationships only |

## UML diagram

`docs/uml.mmd` is the source. `tests/test_uml.py` fails if a class or public method in the code is missing from it, so update the diagram whenever you change a class. To re-render the image:

```bash
npx -p @mermaid-js/mermaid-cli mmdc -i docs/uml.mmd -o docs/uml.png -s 3 -t neutral -b white
```

## Deployment

Live at https://studyflow-one-ashen.vercel.app (Vercel project `studyflow`, personal account).

- On Vercel the app saves to a Neon Postgres database (`PostgresStorage`), because Vercel doesn't keep files between requests. Locally, with no `DATABASE_URL`, it saves to a JSON file (`JsonStorage`).
- Vercel settings: framework preset **Flask**; environment variables `DATABASE_URL` and `SECRET_KEY` (both sensitive, production only). Python version comes from `.python-version`.
- Redeploy from this folder: `vercel deploy --prod`
- The app's "today" is Nairobi time. Set `STUDYFLOW_TIMEZONE` (e.g. `Europe/London`) to change it.

To run the Postgres tests locally, point `TEST_DATABASE_URL` at a throwaway database; without it they are skipped.
