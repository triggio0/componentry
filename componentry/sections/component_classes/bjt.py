from ..base import Section
from ..helpers import transistor_drawing

class BJT(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("part", 10, 3), ("polarity", 10, 4), ("vce_max", 9, 5),
                        ("ic_max", 8, 6), ("package", 10, 7), ("notes", 20, 8), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        return transistor_drawing(entry)
