from database import parse_quantity
from ..base import Section
from ..helpers import printed

class Capacitor(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("capacitance", 13, 3), ("voltage", 9, 4), ("type", 13, 5), 
                        ("polarized", 11, 8), ("smd", 6, 7), ("package", 10, 6), ("notes", 20, 9), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        kind = entry.get("type")
        return kind if kind in ("electrolytic", "film", "tantalum") else "disc"

    def drawing_details(self, entry):
        if entry.get("type") == "ceramic":
            return {"printed": [self._ceramic_code(entry.get("capacitance", "")), *printed(entry, "voltage")]}
        return {"printed": printed(entry, "voltage", "capacitance")}

    @staticmethod
    def _ceramic_code(capacitance) -> str:
        """Two digits and the number of zeros, in pF: '100 nF' -> '104'. Below 10 pF: '1.5 pF' -> '1R5'."""
        values = parse_quantity(capacitance)
        if not values or values[0] <= 0:
            return ""
        pf = values[0] * 1e12
        if pf < 9.95:
            return f"{pf:.1f}".replace(".", "R")
        mantissa, exp = f"{pf:.1e}".split("e")
        return f"{mantissa.replace('.', '')}{int(exp) - 1}"

'''
# ind
self.columns = [("id", 5, 1), ("inductance", 12, 3), ("max_current", 13, 4), ("dcr", 6, 5),
                ("smd", 6, 7), ("package", 10, 6), ("notes", 20, 8), ("qty", 5, 2)]

# dio
self.columns = [("id", 5, 1), ("part", 10, 3), ("type", 10, 4), ("max_voltage", 13, 5),
                ("max_current", 13, 6), ("smd", 6, 7), ("notes", 20, 8), ("qty", 5, 2)]

# led
self.columns = [("id", 5, 1), ("color", 10, 3), ("vf", 6, 5), ("current", 9, 6),
                ("size", 8, 4), ("smd", 6, 7), ("notes", 20, 8), ("qty", 5, 2)]

# bjt
self.columns = [("id", 5, 1), ("part", 10, 3), ("polarity", 10, 4), ("vce_max", 9, 5),
                ("ic_max", 8, 6), ("package", 10, 7), ("notes", 20, 8), ("qty", 5, 2)]

# mos
self.columns = [("id", 5, 1), ("part", 12, 3), ("channel", 9, 4), ("vds_max", 9, 5),
                ("id_max", 8, 6), ("rds_on", 8, 7), ("package", 10, 8), ("notes", 20, 9), ("qty", 5, 2)]

# rly
self.columns = [("id", 5, 1), ("coil_voltage", 14, 3), ("contact_rating", 16, 4),
                ("config", 8, 5), ("package", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]

# fus
self.columns = [("id", 5, 1), ("current", 9, 3), ("voltage", 9, 4), ("type", 8, 5),
                ("package", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]

# pot
self.columns = [("id", 5, 1), ("max_resistance", 16, 3), ("taper", 8, 4), ("type", 8, 5),
                ("mounting", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]

# msc
self.columns = [("id", 5, 1), ("name", 20, 3), ("details", 30, 4), ("notes", 20, 5), ("qty", 5, 2)]
'''