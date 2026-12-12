from ..base import Section

class Miscellaneous(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("name", 20, 3), ("details", 18, 4), ("notes", 20, 5), ("qty", 5, 2)]
        self.do_checks()
