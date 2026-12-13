"""Recognizes the components from what is printed on them.

    recognize("bjt", "bc547b")  -> Match(name="BC547B", values={"polarity": "NPN", ...})
    recognize("cap", "104")     -> Match(name=None, values={"capacitance": "100 nF", ...})

parts.py    looks for the part numbers: the tables in data/*.txt and the families in families.py
codes.py    reads the values: 104, 4k7, color bands...
defaults.py what is usually true, from data/implied.toml and data/standard.toml
"""
from .parts import Match, find_part, part_names, recognize, section_of
from .defaults import complete_number, implied, standard_values
