from .base import Section
from .cover import Cover
from .index import Index
from .component_classes.resistor import Resistor
from .component_classes.capacitor import Capacitor
from .component_classes.inductor import Inductor
from .component_classes.diode import Diode
from .component_classes.led import LED
from .component_classes.bjt import BJT
from .component_classes.mosfet import MOSFET
from .component_classes.relay import Relay
from .component_classes.fuse import Fuse
from .component_classes.potentiometer import Potentiometer
from .component_classes.miscellaneous import Miscellaneous

CLASS_NAMES = {
    "cvr": Cover,
    "idx": Index,
    "res": Resistor,
    "cap": Capacitor,
    "ind": Inductor,
    "dio": Diode,
    "led": LED,
    "bjt": BJT,
    "mos": MOSFET,
    "rly": Relay,
    "fus": Fuse,
    "pot": Potentiometer,
    "msc": Miscellaneous,
}

def create_section(key, db, pages):
    cls = CLASS_NAMES.get(key, Section)
    return cls(key, db, pages)