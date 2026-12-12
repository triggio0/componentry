from ..base import Section

class Potentiometer(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("max_resistance", 16, 3), ("taper", 8, 4), ("type", 10, 5),
                        ("mounting", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        return "potentiometer"
