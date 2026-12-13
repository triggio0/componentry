from ..base import Section
from ..helpers import printed

class Diode(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("part", 10, 3), ("type", 10, 4), ("max_voltage", 13, 5),
                        ("max_current", 13, 6), ("smd", 6, 7), ("notes", 20, 8), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        text = f"{entry.get('type')} {entry.get('part')}".lower()
        return "bridge" if "bridge" in text else "diode"

    def drawing_details(self, entry):
        return {"printed": printed(entry, "part")}
