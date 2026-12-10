"""Where the Planner is saved between visits."""

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from .errors import StorageError
from .planner import Planner


class Storage(ABC):
    """Abstract storage. Subclasses decide *where* data lives; the rest of the
    app only calls load(), save(), or uses a `with` block.

    Context manager (object lifecycle):
        with storage as planner:
            planner.add_course(...)
    loads on entry and saves on exit, but only if no error happened, so a
    half-finished change is never written.
    """

    @abstractmethod
    def load(self):
        """Return the saved Planner, or a new empty one."""

    @abstractmethod
    def save(self, planner):
        """Write the Planner so the next load() returns it."""

    def __enter__(self):
        self._planner = self.load()
        return self._planner

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is None:
            self.save(self._planner)
        return False  # never hide the error; let it reach the caller


class JsonStorage(Storage):
    """Saves to a JSON file on disk. Used locally and in tests."""

    def __init__(self, path):
        self._path = Path(path)

    def load(self):
        if not self._path.exists():
            return Planner()
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return Planner.from_dict(data)
        except (ValueError, KeyError) as error:
            # Don't start fresh here: the next save would overwrite the user's data.
            raise StorageError(f"Could not read {self._path}: {error}") from error

    def save(self, planner):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Write a temporary file first, then swap it in, so a crash
        # mid-write can't leave a half-written data file.
        temp_path = self._path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(planner.to_dict(), indent=2), encoding="utf-8")
        os.replace(temp_path, self._path)


class PostgresStorage(Storage):
    """Saves to a Postgres database. Used on Vercel, where files written to
    disk are lost between requests.

    The whole Planner is stored as one JSON document in a one-row table, the
    same shape JsonStorage writes to a file, so there is very little SQL.
    """

    def __init__(self, url):
        self._url = url

    def _connect(self):
        connection = psycopg.connect(self._url)
        connection.execute(
            "CREATE TABLE IF NOT EXISTS studyflow (id INT PRIMARY KEY, data JSONB NOT NULL)")
        return connection

    def load(self):
        with self._connect() as connection:
            row = connection.execute("SELECT data FROM studyflow WHERE id = 1").fetchone()
        if row is None:
            return Planner()
        try:
            return Planner.from_dict(row[0])
        except (ValueError, KeyError) as error:
            raise StorageError(f"Could not read saved data: {error}") from error

    def save(self, planner):
        # shortcut: two saves at the same moment can overwrite each other; fine for one user, lock the row if several people share the data.
        with self._connect() as connection:  # commits when the block ends without an error
            connection.execute(
                "INSERT INTO studyflow (id, data) VALUES (1, %s) "
                "ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data",
                [Jsonb(planner.to_dict())])
