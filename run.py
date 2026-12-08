"""Startup helper: `python run.py` works from the repository root without installing anything."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from custody_assistant.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
