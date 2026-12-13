"""Part number -> what is known about it."""
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from ..database import SCHEMAS
from ..sections.helpers import edit_text, parse_value
from . import codes, families

DATA_PATH = Path(__file__).resolve().parent / "data"
CODE_COLUMNS = {"part", "name"}     # the columns with the part number itself
MAX_SUFFIX = 12                     # longest thing that can follow a known part number: BC337-40, MMBT3904LT1G


@dataclass
class Match:
    name: str | None = None         # the part number; None = the code is only a value (104, 4k7)
    values: dict[str, str] = field(default_factory=dict)    # column -> text, as it's shown while editing
    known_as: str | None = None     # the known part, if the code is not exactly that (a marking, a variant)
    guessed: bool = False           # deduced from how the name is made, could be wrong
    unknown_words: list[str] = field(default_factory=list)


# ___ TABLES ______________________________________________
@dataclass
class Table:
    parts: dict[str, dict]      # normalized name -> {column: text}
    names: dict[str, str]       # normalized name -> name
    markings: dict[str, str]    # normalized marking -> name of the part

def normalize(code):
    """'bc 337-40' -> 'BC33740'"""
    return re.sub(r"[\s\-_/.]", "", code.upper())

def to_texts(section, values):
    """{column: number or text} -> {column: text as it's shown while editing}, without the unknown ones."""
    types = dict(SCHEMAS[section])
    texts = {}
    for column, value in values.items():
        if value is None: continue
        if isinstance(value, str): value = parse_value(column, types[column], value)
        texts[column] = edit_text(column, value)
    return texts

@lru_cache
def load_table(section) -> Table:
    table = Table({}, {}, {})
    path = DATA_PATH / f"{section}.txt"
    if not path.exists(): return table
    columns = [column for column, _ in SCHEMAS[section] if column not in CODE_COLUMNS]
    if section == "rly": columns.remove("coil_voltage")     # it's in the rest of the code
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"): continue
        left, _, names = line.partition(" : ")
        left = left.strip()
        if left.startswith("marking "):
            table.markings.update((normalize(marking), left.split()[1]) for marking in names.split())
            continue
        fields = [left] if len(columns) == 1 else left.split()
        values = {column: text.replace("/", " ") if column == "contact_rating" else text
                  for column, text in zip(columns, fields, strict=True) if text != "-"}
        values = to_texts(section, values)
        for name in names.split():
            table.parts[normalize(name)] = values
            table.names[normalize(name)] = name
    return table

@lru_cache
def part_names(section) -> list[str]:
    """Everything that can be suggested for a code."""
    return list(dict.fromkeys([*load_table(section).names.values(), *families.NAMES.get(section, [])]))


# ___ LOOKUP ______________________________________________
def _spellings(section, code):
    """The code, then what it could be short for: some makers don't print the first letters."""
    yield code
    if section in ("bjt", "mos") and re.match(r"[A-DJK]\d{2,4}", code): yield "2S" + code       # C1815
    if section == "mos":
        if re.match(r"[PWDBF]\d+N", code): yield "ST" + code                                    # P55NF06
        if re.match(r"(F|L|F[BDLPRUZ]|L[BLRUZ]|LML)\d", code): yield "IR" + code                # LR7843

def _family(section, code):
    read = families.READERS.get(section)
    values = read(code.replace(" ", "")) if read else None
    return to_texts(section, values) if values else None

def _variant(section, code) -> Match | None:
    """A known part followed by something: gain group, package, reel. 'BC337-40', '2N7002LT1G'."""
    table = load_table(section)
    for end in range(len(code) - 1, 1, -1):
        base, suffix = normalize(code[:end]), code[end:]
        if base not in table.parts or len(suffix) > MAX_SUFFIX: continue
        # letters after a short name are more likely another part
        if suffix[0] not in "-/. " and (suffix[0].isdigit() or len(base) < 4): continue
        values = table.parts[base]
        if section == "mos" and base.startswith("IR") and suffix[0] == "S" and values["package"] == "TO-220":
            values = {**values, "package": "TO-263"}        # IRF540NS
        return Match(code, values, known_as=table.names[base])

def _relay(code) -> Match | None:
    """The longest series the code starts with, the coil voltage is after it."""
    table = load_table("rly")
    for end in range(len(code), 1, -1):
        values = table.parts.get(normalize(code[:end]))
        if values is None: continue
        rest = code[end:]
        found = {"coil_voltage": codes.coil_voltage(rest), "config": codes.relay_config(rest)}
        return Match(code, {**values, **to_texts("rly", found)}, known_as=table.names[normalize(code[:end])])

def find_part(section, text) -> Match | None:
    """Only real part numbers, no values (104) and no guesses."""
    text = text.strip().upper()
    if not text: return None
    if section == "rly": return _relay(text)
    table = load_table(section)
    for code in _spellings(section, text):
        if normalize(code) in table.parts:
            return Match(table.names[normalize(code)], table.parts[normalize(code)])
        marked = table.markings.get(normalize(code))
        if marked:
            return Match(marked, {**table.parts[normalize(marked)], **_smd_version(section, marked)}, known_as=marked)
        values = _family(section, code)
        if values: return Match(code, values)
        match = _variant(section, code)
        if match: return match
    return None

def _smd_version(section, name):
    """What changes in a part if it was recognized from an SMD marking."""
    if section == "dio": return {"smd": "v"}
    package = load_table(section).parts[normalize(name)]["package"]
    return {"package": "SOT-23"} if package.startswith("TO-") else {}

def recognize(section, text) -> Match | None:
    """What is known about a code, None if nothing."""
    match = find_part(section, text)
    if match: return match
    values = codes.read_whole(section, text)
    if values:
        colors = " " in text.strip()
        return Match(None if colors else text.strip().upper(), to_texts(section, values))
    values, unknown = codes.read_words(section, text)
    if values: return Match(None, to_texts(section, values), unknown_words=unknown)
    guess = families.GUESSERS.get(section)
    code = normalize(text)
    if guess and not section_of(text, other_than=section):
        values = guess(code)
        if values: return Match(text.strip().upper(), to_texts(section, values), guessed=True)
    return None

def section_of(text, other_than) -> str | None:
    """The section where a part number belongs, if it's not the one it was typed in."""
    if len(normalize(text)) < 4: return None        # markings and the like: they could be anything
    for section in SCHEMAS:
        if section != other_than and normalize(text) not in load_table(section).markings \
                and find_part(section, text):
            return section
    return None
