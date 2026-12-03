import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def data_dir():
    if os.getenv("ARENA_DATA_DIR"):
        return Path(os.environ["ARENA_DATA_DIR"]).expanduser()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "TwentyQuestionsArena"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "twenty-questions-arena"
