from ...database import parse_quantity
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
