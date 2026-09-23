import os
import tempfile

# Point the app at an isolated, throwaway SQLite file before any app module
# (which reads DATABASE_URL at import time) gets imported by a test.
_db_fd, _db_path = tempfile.mkstemp(suffix=".db")
os.close(_db_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"
os.environ["ENV"] = "test"
