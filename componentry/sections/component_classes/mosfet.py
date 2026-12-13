from ..base import Section
from ..helpers import transistor_drawing

class MOSFET(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("part", 12, 3), ("channel", 9, 4), ("vds_max", 9, 5),
                        ("id_max", 8, 6), ("rds_on", 8, 7), ("package", 10, 8), ("notes", 20, 9), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        return transistor_drawing(entry)
