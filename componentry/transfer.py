"""Import and export of the catalogue: as .csv (one file per section) or .db (a copy of the database).

An import has two steps: read_csv/read_db only check the files and say what would change, then
import_csv/import_db do it, after saving a backup. Either everything is imported or nothing is."""
import csv
import io
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from .database import COMMON, SCHEMAS, Database
from .paths import DATA_DIR
from .sections.helpers import SECTION_NAMES, edit_text, parse_value

EXPORTS = DATA_DIR / "exports"
BACKUPS = DATA_DIR / "backups"

# what can go wrong with a file: the message is for the user
ERRORS = (OSError, sqlite3.Error, csv.Error, ValueError)


@dataclass
class SectionChanges:
    """What a .csv file would do to a section."""
    section: str
    new: list[dict] = field(default_factory=list)
    changed: dict[int, dict] = field(default_factory=dict)  # id: only the columns that change
    missing: list[int] = field(default_factory=list)        # ids in the catalogue but not in the file
    errors: list[str] = field(default_factory=list)         # one per invalid row: they are skipped
    ignored_columns: list[str] = field(default_factory=list)


# ___ FILES _______________________________________________
def _free_path(folder: Path, suffix="") -> Path:
    """2026-12-13.db, then 2026-12-13-2.db...: never an existing one."""
    folder.mkdir(exist_ok=True)
    today, n = date.today().isoformat(), 1
    while (path := folder / f"{today}{f'-{n}' if n > 1 else ''}{suffix}").exists():
        n += 1
    return path

def short_path(path: Path) -> str:
    """Relative to the folder of the catalogue, if it's inside of it."""
    return str(path.relative_to(DATA_DIR)) if path.is_relative_to(DATA_DIR) else str(path)

def full_path(path: Path) -> str:
    """To find it outside of the app: '~/componentry/exports/2026-12-13.db'."""
    home = Path.home()
    return str(Path("~") / path.relative_to(home)) if path.is_relative_to(home) else str(path)

def typed_path(text: str) -> Path:
    """A path typed, or dragged into the terminal (which adds quotes or backslashes)."""
    text = text.strip()
    path = DATA_DIR / Path(text).expanduser()
    if not path.exists():
        if len(text) > 1 and text[0] == text[-1] and text[0] in "'\"":
            text = text[1:-1]
        else:
            text = re.sub(r"\\(.)", r"\1", text)
        path = DATA_DIR / Path(text).expanduser()
    return path

def _files(folder: Path, suffix: str) -> list[Path]:
    if not folder.is_dir():
        return []
    return [path for path in sorted(folder.iterdir())
            if path.suffix.lower() == suffix and path.is_file() and not path.name.startswith(".")]

def csv_sources() -> list[Path]:
    """What can be imported from the exports folder, newest first: .csv files, and folders of them."""
    folders = [path for path in EXPORTS.iterdir() if _files(path, ".csv")] if EXPORTS.is_dir() else []
    return _newest_first(folders + _files(EXPORTS, ".csv"))

def db_sources() -> list[Path]:
    return _newest_first(_files(EXPORTS, ".db") + _files(BACKUPS, ".db"))

def _newest_first(paths):
    return sorted(paths, key=lambda path: path.stat().st_mtime, reverse=True)

def section_of(path: Path) -> str | None:
    """'res.csv', 'new resistors.csv' -> 'res'; None if the name doesn't say it."""
    words = set(re.split(r"[^a-z0-9]+", path.stem.lower()))
    found = [key for key, name in SECTION_NAMES.items()
             if words & {key, name.lower(), name.lower().removesuffix("s")}]
    return found[0] if len(found) == 1 else None


# ___ EXPORT ______________________________________________
def export_csv(database: Database) -> Path:
    folder = _free_path(EXPORTS)
    folder.mkdir()
    for section in SCHEMAS:
        columns = database.columns(section)
        # utf-8-sig: otherwise Excel doesn't read Ω and µ
        with open(folder / f"{section}.csv", "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            for entry in database.get_entries(section):
                writer.writerow([_csv_text(name, entry[name]) for name in columns])
    return folder

def _csv_text(name, value) -> str:
    """Values are written as they are typed in the app (4.7 kΩ), texts exactly as they are."""
    return value if isinstance(value, str) else edit_text(name, value)

def export_db(database: Database) -> Path:
    path = _free_path(EXPORTS, ".db")
    database.save_copy(path)
    return path

def backup(database: Database) -> Path:
    path = _free_path(BACKUPS, ".db")
    database.save_copy(path)
    return path


# ___ IMPORT .CSV _________________________________________
def read_csv(path: Path, database: Database, section: str | None = None) -> list[SectionChanges]:
    """path: a file, or a folder with one file per section.
    section: only for a file, when its name doesn't say it."""
    if path.is_dir():
        files = [(section_of(file), file) for file in _files(path, ".csv")]
        files = [(key, file) for key, file in files if key]
        if not files:
            raise ValueError("no file named after a section (res.csv, cap.csv...) in that folder")
        keys = [key for key, _ in files]
        for key in keys:
            if keys.count(key) > 1:
                raise ValueError(f"more than one file for {SECTION_NAMES[key]} in that folder")
    elif path.is_file():
        files = [(section or section_of(path), path)]
    else:
        raise ValueError(f"{short_path(path)} doesn't exist")
    return [_read_section(file, key, database) for key, file in files]

def _read_rows(path: Path) -> list[list[str]]:
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")      # Excel, if not saved as utf-8
    first_line = text.partition("\n")[0]
    delimiter = max(",;\t", key=first_line.count)           # ; where the decimal separator is a comma
    return list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))

def _read_section(path: Path, section: str, database: Database) -> SectionChanges:
    rows = _read_rows(path)
    header = [name.strip().lower() for name in rows[0]] if rows else []
    types = database.column_types(section)
    known = [name for name in header if name in types]
    if not set(known) - {"id"}:
        raise ValueError(f"{path.name}: the first row must have the names of the columns ({', '.join(types)})")
    if len(known) != len(set(known)):
        raise ValueError(f"{path.name}: a column is there twice")

    changes = SectionChanges(section, ignored_columns=[name for name in header if name and name not in types])
    entries = {entry["id"]: entry for entry in database.get_entries(section)}
    seen = set()
    for n, cells in enumerate(rows[1:], start=2):           # the same numbers as in a spreadsheet
        cells = [cell.strip() for cell in cells]
        if not any(cells):
            continue
        try:
            if any(cells[len(header):]):
                raise ValueError("more values than columns")
            texts = {name: text for name, text in zip(header, cells) if name in types}
            entry_id = _parse_id(texts.pop("id", ""))
            if entry_id in seen:
                raise ValueError(f"id {entry_id} is there twice")
            if entry_id is not None:
                seen.add(entry_id)

            if entry_id in entries:
                values = _changed_values(entries[entry_id], texts, types)
                if values:
                    changes.changed[entry_id] = values
            else:
                if not any(texts.values()):
                    raise ValueError("it's empty")
                values = {name: _parse(name, types, text) for name, text in texts.items()}
                changes.new.append(values if entry_id is None else {"id": entry_id, **values})
        except ValueError as e:
            changes.errors.append(f"row {n}: {e}")
    changes.missing = [entry_id for entry_id in entries if entry_id not in seen]
    return changes

def _parse_id(text) -> int | None:
    if not text:
        return None         # a new component
    if not re.fullmatch(r"[0-9]{1,18}", text):
        raise ValueError(f"{text!r} is not a valid id")
    return int(text)

def _parse(name, types, text):
    try:
        return parse_value(name, types[name], text)
    except ValueError as e:
        raise ValueError(f"{name} {text!r}: {e}") from None

def _changed_values(entry, texts, types) -> dict:
    values = {}
    for name, text in texts.items():
        if text == _csv_text(name, entry[name]).strip():
            continue        # as it was exported: not parsed, so it keeps its exact value
        value = _parse(name, types, text)
        if value != entry[name]:
            values[name] = value
    return values

def import_csv(database: Database, changes: list[SectionChanges], delete_missing=False) -> Path:
    """Returns the path of the backup."""
    saved = backup(database)
    database.apply_changes(changes, delete_missing)
    return saved


# ___ IMPORT .DB __________________________________________
def read_db(path: Path) -> dict[str, list[dict]]:
    """{section: entries} for the sections in the file."""
    if not path.is_file():
        raise ValueError(f"{short_path(path)} doesn't exist" if not path.exists() else "that's a folder")
    with open(path, "rb") as f:
        if f.read(16) != b"SQLite format 3\0":
            raise ValueError(f"{path.name} is not a database")

    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        sections = {}
        for section, extra in SCHEMAS.items():
            in_file = {row["name"] for row in conn.execute(f'PRAGMA table_info("{section}")')}
            if "id" not in in_file:
                continue
            columns = ", ".join(f'"{name}"' for name, _ in COMMON + extra if name in in_file)
            sections[section] = [dict(row) for row in conn.execute(f'SELECT {columns} FROM "{section}"')]
    finally:
        conn.close()
    if not sections:
        raise ValueError(f"{path.name} is not a catalogue")
    return sections

def import_db(database: Database, sections: dict[str, list[dict]]) -> Path:
    """Returns the path of the backup."""
    saved = backup(database)
    database.replace_sections(sections)
    return saved
