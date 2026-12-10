import os
import tempfile
import unittest
from pathlib import Path

from studyflow.assessments import Exam
from studyflow.course import Course
from studyflow.errors import StorageError
from studyflow.storage import JsonStorage, PostgresStorage


class JsonStorageTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "data.json"
        self.storage = JsonStorage(self.path)

    def tearDown(self):
        self.folder.cleanup()

    def test_missing_file_gives_empty_planner(self):
        self.assertEqual(self.storage.load().courses, [])

    def test_with_block_saves_changes(self):
        with self.storage as planner:
            course = planner.add_course(Course("BIT223", "OOP I"))
            course.add_assessments(Exam("Final", "2027-01-20", 50, 20))
        loaded = self.storage.load()
        self.assertEqual(loaded.to_dict(), planner.to_dict())

    def test_with_block_does_not_save_after_error(self):
        with self.assertRaises(RuntimeError):
            with self.storage as planner:
                planner.add_course(Course("BIT223", "OOP I"))
                raise RuntimeError("something broke halfway")
        self.assertEqual(self.storage.load().courses, [])

    def test_corrupt_file_raises_instead_of_starting_fresh(self):
        self.path.write_text("{ not json", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.storage.load()


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"),
                     "set TEST_DATABASE_URL to a throwaway Postgres database to run these")
class PostgresStorageTests(unittest.TestCase):
    def setUp(self):
        self.storage = PostgresStorage(os.environ["TEST_DATABASE_URL"])
        with self.storage._connect() as connection:
            connection.execute("DELETE FROM studyflow")

    def test_empty_database_gives_empty_planner(self):
        self.assertEqual(self.storage.load().courses, [])

    def test_save_then_load_and_overwrite(self):
        with self.storage as planner:
            course = planner.add_course(Course("BIT223", "OOP I"))
            course.add_assessments(Exam("Final", "2027-01-20", 50, 20))
        self.assertEqual(self.storage.load().to_dict(), planner.to_dict())
        with self.storage as planner:  # second save updates the same row
            planner.remove_course(course.id)
        self.assertEqual(self.storage.load().courses, [])

    def test_with_block_does_not_save_after_error(self):
        with self.assertRaises(RuntimeError):
            with self.storage as planner:
                planner.add_course(Course("BIT223", "OOP I"))
                raise RuntimeError("something broke halfway")
        self.assertEqual(self.storage.load().courses, [])


if __name__ == "__main__":
    unittest.main()
