from ..base import Section

class Inductor(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("inductance", 12, 3), ("max_current", 13, 4), ("dcr", 6, 5),
                        ("smd", 6, 7), ("package", 10, 6), ("notes", 20, 8), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        package = entry.get("package")
        return f"inductor_{package}" if package in ("axial", "toroid") else "inductor_radial"
