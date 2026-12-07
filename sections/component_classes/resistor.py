import curses
from ..base import Section

class Resistor(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("resistance", 12, 3), ("tolerance", 11, 15), ('power', 7, 5), 
                        ("bands", 7, 6), ("smd", 6, 7), ("package", 10, 8), ("notes", 20, 9), ("qty", 5, 2)] 
        self.do_checks()

    