"""Where the files of the user are: the catalogue, the exports and the backups."""
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent

# In a clone of the repo they are inside of it. If the app was installed they are in the home folder:
# the one of the app is replaced at every update.
DATA_DIR = _REPO if (_REPO / "pyproject.toml").is_file() else Path.home() / "componentry"
