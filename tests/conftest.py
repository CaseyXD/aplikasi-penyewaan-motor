"""Keep integration tests away from the working rental database."""
import os
import tempfile
from pathlib import Path

_test_dir = tempfile.TemporaryDirectory(prefix="baliride-")
os.environ["APP_ENV"] = "development"
os.environ["APP_SECRET_KEY"] = ""
os.environ["DB_PATH"] = str(Path(_test_dir.name) / "test.db")
