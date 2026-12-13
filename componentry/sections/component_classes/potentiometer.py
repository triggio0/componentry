from ..base import Section

class Potentiometer(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("max_resistance", 16, 3), ("taper", 8, 4), ("type", 10, 5),
                        ("mounting", 10, 6), ("notes", 20, 7), ("qty", 5, 2)]
        self.do_checks()

    def drawing_name(self, entry):
        kind = entry.get("type")
        if kind == "slide":
            return "potentiometer_slide"
        # the multiturn ones for panels have a shaft
        if kind == "trimmer" or (kind == "multiturn" and entry.get("mounting") != "panel"):
            return "potentiometer_trimmer"
        return "potentiometer_rotary"
