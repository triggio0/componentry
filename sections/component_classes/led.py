from ..base import Section

class LED(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("color", 10, 3), ("vf", 6, 5), ("current", 9, 6),
                        ("size", 8, 4), ("smd", 6, 7), ("notes", 20, 8), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        return "led"

    def drawing_details(self, entry):
        return {"light": entry.get("color", "")}
