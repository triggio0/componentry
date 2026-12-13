"""What is usually true about a component: the standard values and what a field says about the others."""
import re
import tomllib
from functools import lru_cache
from ..sections.helpers import UNITS
from .parts import DATA_PATH

# what a number alone can stand for, most likely first: in a capacitance 47 = 47 pF, 47 nF, 47 µF
_PREFIXES = {"Ω": ["", "k", "M"], "F": ["p", "n", "µ"], "H": ["µ", "n", "m"], "A": ["", "m"], "W": ["", "m"],
             "V": [""], "%": [""]}
_COLUMN_PREFIXES = {"rds_on": ["m", ""], "dcr": ["", "m"]}

@lru_cache
def _load(name) -> dict:
    with open(DATA_PATH / name, "rb") as f:
        return tomllib.load(f)

def standard_values(section, column) -> list[str]:
    return _load("standard.toml").get(section, {}).get(column, [])

def implied(section, texts) -> dict[str, str]:
    """{column: text} for the columns that can be deduced from the other ones (texts)."""
    rules = _load("implied.toml").get(section, {})
    found = {}
    for column, values in rules.items():
        known = (texts.get(column) or found.get(column) or "").lower()
        for value, consequences in values.items():
            if value.lower() == known:
                found = {**consequences, **found}
    return found

def complete_number(column, text) -> list[str]:
    """'47' -> ['47 Ω', '47 kΩ', '47 MΩ']"""
    unit = UNITS.get(column)
    if not unit or not re.fullmatch(r"\d+([.,]\d+)?", text): return []
    number = text.replace(",", ".")
    if unit == "%": return [f"{number}%"]
    return [f"{number} {prefix}{unit}" for prefix in _COLUMN_PREFIXES.get(column, _PREFIXES[unit])]
