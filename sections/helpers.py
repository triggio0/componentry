import tomllib
from pathlib import Path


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


def format_si(value, unit=""):
    """4700 -> '4.7kΩ', 1e-7 -> '100nF', 0.02 -> '20mA'."""
    if value == 0:
        return f"0{unit}"
    sign = "-" if value < 0 else ""
    v = float(f"{abs(value):.3g}")
    factor, prefix = 0, 0
    for factor, prefix in SI_STEPS:
        if v >= factor * (1 - 1e-9):
            break
    return f"{sign}{v / factor:.3g} {prefix}{unit}"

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