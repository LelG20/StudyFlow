# StudyFlow — project context

Final project for **BIT223 Object Oriented Programming I** (Africa International University, SCET).
Author: Leon Gikonyo Muchunga (251191BSIT). Language: **Python**.

## What StudyFlow is

A deadline, workload and grade planner for students. It keeps coursework, deadlines, grades and study plans in one place.

Core features (from the concept note):
1. **Weighted grade tracking**: enter assignment marks and percentage weights; see each course's current weighted grade from graded work.
2. **Deadline and progress notifications**: reminders before due dates and prompts at planned work checkpoints.
3. **Commitment-aware schedule**: enter classes and unavailable times; StudyFlow places study blocks in the free time and flags workload that won't fit.
4. **Progress overview**: upcoming tasks, completed work, remaining workload, current course grades.

Each assignment has: due date, estimated effort, mark, percentage weight.

## How it is graded (60 marks)

| Criterion | Marks |
|---|---|
| Problem definition & objectives | 5 |
| Class & object design | 8 |
| Encapsulation & abstraction | 7 |
| Inheritance & composition | 6 |
| Polymorphism, overriding & overloading approaches | 6 |
| Constructors & object lifecycle | 4 |
| Functionality & demo | 8 |
| Code quality, modularity, reusability | 4 |
| Testing, debugging, error handling | 4 |
| Presentation | 4 |
| Technical Q&A | 4 |

The code must visibly demonstrate each of these (a procedural app fails):
- Meaningful classes with constructors, objects that interact.
- Encapsulation: private/protected attributes, properties for controlled access. Abstraction: abstract base classes (`abc`).
- Inheritance with `super()`; composition/aggregation (e.g. a Course *has* Assignments).
- Polymorphism and method overriding (common method, different behaviour per subclass).
- "Overloading" the Python way: default args, `*args`/`**kwargs`, or `functools.singledispatchmethod`.
- Object lifecycle: `__init__`, and where it fits `__str__`/`__repr__`, `__del__`, or context managers.
- Input validation, exception handling (custom exceptions are a plus), and tests.

## Deliverables

- Full Python source code, in modules.
- UML class diagram that matches the real code.
- This GitHub repo with docs.
- 5–8 slide PowerPoint: title/intro; problem & objectives; system design; design questions that led to the OOP choices; OOP concepts with code examples; UML; challenges & lessons; conclusion & future work.
- Live demo and technical defense. **The examiner may ask Leon to change the code on the spot.**

## How to work on this project

- Leon must understand and defend every line, and AI use must be acknowledged. Keep code plain and readable, avoid clever tricks, and explain the OOP reasoning behind design choices as we go.
- Every OOP concept above should map to a specific, nameable place in the code, so it's easy to point to in the presentation and Q&A.
- Keep the UML diagram in sync with the code.

## Decisions

- **Interface: web app on Vercel, built with Flask + Jinja templates.** Pages are rendered by Python on the server, with little or no JavaScript, so nearly all the code (and so the marks) is Python OOP.
- **Storage: an abstract `Storage` class with two subclasses.** `JsonStorage` saves to a local file (for development, the live demo and tests). `PostgresStorage` saves to a Neon Postgres database (for Vercel, whose filesystem doesn't keep files between requests). Both just load and save the whole app state as one JSON document, so there is almost no SQL to defend. The app picks one by checking whether `DATABASE_URL` is set. This also gives a clean example of abstraction and polymorphism.
- **Notifications: in-app.** The dashboard shows overdue items, items due soon and checkpoint prompts, worked out each time the page loads. No email or push notifications.
- **Tests: `unittest`** (standard library, nothing to install). Test classes inherit from `TestCase`, which is OOP too.
- **Single user, no login.** Anyone with the Vercel URL can see and edit the data, which is fine for a class demo.
