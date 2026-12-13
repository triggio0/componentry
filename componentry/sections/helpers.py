import math
import re
import tomllib
from pathlib import Path
from ..database import parse_quantity


SECTION_NAMES = {       # in the order of the index
    "res": "Resistors", "cap": "Capacitors", "ind": "Inductors", "dio": "Diodes", "led": "LEDs",
    "bjt": "BJTs", "mos": "MOSFETs", "rly": "Relays", "fus": "Fuses", "pot": "Potentiometers",
    "msc": "Miscellaneous",
}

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
    """4700 -> '4.7 kΩ', 1e-7 -> '100 nF', 0.02 -> '20 mA'."""
    if value == 0:
        return f"0{unit}"
    sign = "-" if value < 0 else ""
    v = float(f"{abs(value):.{digits}g}")
    for factor, prefix in SI_STEPS:
        if v >= factor * (1 - 1e-9):
            break
    return f"{sign}{v / factor:.{digits}g} {prefix}{unit}"

def format_entries(entries):
    return [format_entry(entry) for entry in entries]

def format_entry(entry) -> dict[str, str]:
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

def load_large_words():
    with open(LARGE_WORDS_PATH, "rb") as f:
        return tomllib.load(f)
LARGE_WORDS = load_large_words()

# for the drawing of a component (see Section.drawing_name and Section.drawing_details)
_TRANSISTOR_PACKAGES = {    # drawing: how the packages that use it start; all the others are like a TO-92
    "to220": ("to220", "to126", "to225", "to218", "to247", "to264", "to3p"),    # screw hole
    "sot89": ("sot89", "sot223", "to243", "to252", "to261", "to263", "dpak", "d2pak"),  # smd with a tab
    "sot23": ("sot", "sc", "to236"),                                            # the other smd ones
}

def transistor_drawing(entry) -> str:
    """A few drawings for all the packages: similar ones share the same."""
    package = re.sub(r"[^a-z0-9]", "", str(entry.get("package", "")).lower())     # 'TO-220AB' -> 'to220ab'
    for drawing, starts in _TRANSISTOR_PACKAGES.items():
        if package.startswith(starts):
            return drawing
    return "to92"

def printed(entry, *names) -> list[str]:
    """The values of some fields as they are printed on a component: '150 µF' -> '150µF'."""
    return [str(entry.get(name, "")).replace(" ", "") for name in names]


class Pages:
    """The windows of the two open pages."""
    def __init__(self, left, right):
        self.left, self.right = left, right
        self.h, self.w = self.left.getmaxyx()
