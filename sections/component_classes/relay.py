from ..base import Section

class Relay(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("coil_voltage", 14, 3), ("contact_rating", 16, 4),
                        ("config", 8, 5), ("package", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]
        self.do_checks()
