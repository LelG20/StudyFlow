"""Keeps docs/uml.mmd in step with the code: fails if a class or a public
method is added, renamed or removed without updating the diagram."""

import inspect
import re
import unittest
from pathlib import Path

from studyflow import assessments, course, errors, planner, reminders, schedule, storage

MODULES = [assessments, course, errors, planner, reminders, schedule, storage]
DIAGRAM = (Path(__file__).parent.parent / "docs" / "uml.mmd").read_text(encoding="utf-8")


def classes_in_code():
    return {name: cls for module in MODULES
            for name, cls in inspect.getmembers(module, inspect.isclass)
            if cls.__module__ == module.__name__}


def diagram_block(class_name):
    """The text between `class Name {` and its closing brace ('' if it has no body)."""
    match = re.search(rf"class {class_name} \{{(.*?)\n    \}}", DIAGRAM, re.DOTALL)
    return match.group(1) if match else ""


class UmlTests(unittest.TestCase):
    def test_every_class_is_in_the_diagram(self):
        for name in classes_in_code():
            with self.subTest(cls=name):
                self.assertRegex(DIAGRAM, rf"class {name}\b")

    def test_every_public_method_is_in_its_class_box(self):
        for name, cls in classes_in_code().items():
            for method, value in vars(cls).items():
                is_method = inspect.isfunction(value) or isinstance(value, (staticmethod, classmethod))
                if is_method and (not method.startswith("_") or method == "__init__"):
                    shown = method.replace("_", "#95;") if method == "__init__" else method
                    with self.subTest(method=f"{name}.{method}"):
                        self.assertIn(f"{shown}(", diagram_block(name))


if __name__ == "__main__":
    unittest.main()
