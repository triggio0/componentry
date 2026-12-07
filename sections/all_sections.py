from .base import Section
from .component_classes.resistor import Resistor
from .component_classes.capacitor import Capacitor

CLASS_NAMES = {
    "res": Resistor,
    "cap": Capacitor,
}

def create_section(key, db, pages):
    cls = CLASS_NAMES.get(key, Section)
    return cls(key, db, pages)