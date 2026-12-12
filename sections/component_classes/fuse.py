from ..base import Section

class Fuse(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("current", 9, 3), ("voltage", 9, 4), ("type", 11, 5),
                        ("package", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        if entry.get("type") == "resettable": return "disc"
        return "axial" if entry.get("package") == "axial" else "fuse"
