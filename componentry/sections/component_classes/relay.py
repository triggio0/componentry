from ..base import Section
from ..helpers import printed

class Relay(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("coil_voltage", 14, 3), ("contact_rating", 16, 4),
                        ("config", 8, 5), ("package", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        return "relay"

    def drawing_details(self, entry):
        coil, config = printed(entry, "coil_voltage", "config")
        return {"printed": [config, f"COIL {coil}" if coil else "", entry.get("contact_rating", "")]}
