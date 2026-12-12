import math
import re
import tomllib
from pathlib import Path
from database import parse_quantity


SI_STEPS = [(1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""),
            (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")]

UNITS = {
    "resistance": "Ω", "max_resistance": "Ω", "dcr": "Ω", "rds_on": "Ω",
    "capacitance": "F", "inductance": "H", "power": "W",
    "voltage": "V", "max_voltage": "V", "coil_voltage": "V",
    "vf": "V", "vce_max": "V", "vds_max": "V",
    "current": "A", "max_current": "A", "ic_max": "A", "id_max": "A",
    "tolerance": "%",
}
BOOL_COLS = {"smd", "polarized"}


def format_si(value, unit="", digits=3):
    """4700 -> '4.7kΩ', 1e-7 -> '100nF', 0.02 -> '20mA'."""
    if value == 0:
        return f"0{unit}"
    sign = "-" if value < 0 else ""
    v = float(f"{abs(value):.{digits}g}")
    factor, prefix = 0, 0
    for factor, prefix in SI_STEPS:
        if v >= factor * (1 - 1e-9):
            break
    return f"{sign}{v / factor:.{digits}g} {prefix}{unit}"

def format_entries(entries):
    out = []
    for row in entries:
        out.append(format_entry(row))
    return out

def format_entry(entry)->dict[str, str]:
    new = {}
    for name, val in entry.items():
        if val is None:
            new[name] = ""
        elif name in BOOL_COLS:
            new[name] = "v" if val else "x"
        elif name == "tolerance":
            new[name] = f"{val:g}%"
        elif name in UNITS and isinstance(val, (int, float)):
            new[name] = format_si(val, UNITS[name])
        elif name == "notes":
            new[name] = str(val).replace("\n", " ")
        else:
            new[name] = val
    return new

def edit_text(name, value) -> str:
    """Like format_entry for a single value, but not rounded: it's the text you edit."""
    if name in UNITS and name != "tolerance" and isinstance(value, (int, float)):
        return format_si(value, UNITS[name], digits=10)
    return str(format_entry({name: value})[name])

_TRUE, _FALSE = {"v", "y", "yes", "true", "1"}, {"x", "n", "no", "false", "0"}
_UNIT_RE = re.compile(r"(ohms?|[ΩRFHVAW%])$", re.IGNORECASE)

def parse_value(name, sql_type, text):
    """The opposite of edit_text: ('resistance', 'REAL', '4k7') -> 4700.0.
    Raises ValueError, with a message for the user, if the text makes no sense for that column."""
    text = text.strip()
    if not text:
        return {"qty": 0, "notes": ""}.get(name)    # these two can't be NULL
    if name in BOOL_COLS:
        if text.lower() in _TRUE: return 1
        if text.lower() in _FALSE: return 0
        raise ValueError("type v (yes) or x (no)")
    if sql_type.startswith("TEXT"):
        return text

    text = text.replace("\u2126", "Ω")              # ohm sign -> omega
    values = parse_quantity(text)
    if not values or not math.isfinite(values[0]):
        raise ValueError("not a valid number")

    m = _UNIT_RE.search(text)
    if m:
        unit = m.group().upper()
        unit = "Ω" if unit in ("OHM", "OHMS", "R") else unit
        expected = UNITS.get(name)
        if unit != expected:
            raise ValueError(f"the unit must be {expected}" if expected else "it has no unit")

    value = float(f"{values[0]:.12g}")              # 2.2 * 1e-9 -> 2.2e-9, without float noise
    if sql_type.startswith("INTEGER"):
        if value != int(value) or value >= 2**63:
            raise ValueError("it must be a whole number")
        return int(value)
    return value


LARGE_WORDS_PATH = Path(__file__).resolve().parent.parent / "graphics" / "large_words.toml"
COMPONENTS_ART_PATH = Path(__file__).resolve().parent.parent / "graphics" / "components_art.toml"

def load_large_words():
    with open(LARGE_WORDS_PATH, "rb") as f:
        return tomllib.load(f)
LARGE_WORDS = load_large_words()

def load_components_art():
    with open(COMPONENTS_ART_PATH, "rb") as f:
        return tomllib.load(f)
COMPONENTS_ART = load_components_art()


class Pages:
    def __init__(self, tuple):
        self.left, self.right = tuple
        self.h, self.w = self.left.getmaxyx()