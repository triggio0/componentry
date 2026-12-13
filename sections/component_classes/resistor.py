import curses
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from ..base import Section
from ..helpers import edit_text

DIGIT_COLORS = ["BLACK", "BROWN", "RED", "ORANGE", "YELLOW",
                "GREEN", "BLUE", "VIOLET", "GREY", "WHITE"]
TOLERANCE_COLORS: dict[float, str] = {1: "BROWN", 2: "RED", 0.5: "GREEN", 0.25: "BLUE",
                                      0.1: "VIOLET", 0.05: "GREY", 5: "GOLD", 10: "SILVER"}  # 20% = no band
NO_BAND_TOLERANCE = 20
# what up/down go through on the drawing
MULTIPLIERS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, -2, -1]    # exponents, as in the color code: black ... gold
TOLERANCES = sorted([*TOLERANCE_COLORS, NO_BAND_TOLERANCE])
SI_PREFIX = {"": Decimal(1), "m": Decimal("0.001"), "k": Decimal(1000),
             "K": Decimal(1000), "M": Decimal(10**6), "G": Decimal(10**9)}


class Resistor(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.band = 0       # the selected one, while the cursor is on the drawing
        self.columns = [("id", 5, 1), ("resistance", 12, 3), ("tolerance", 11, 15), ('power', 7, 5),
                        ("bands", 7, 6), ("smd", 6, 7), ("package", 10, 8), ("notes", 20, 9), ("qty", 5, 2)]
        self.do_checks()

# ___ DRAWING ______________________________________________
    def drawing_name(self, entry):
        return "axial"

    def drawing_details(self, entry):
        on_drawing = self.draft is not None and self.draft.on_drawing
        return {"bands": self._band_colors(entry), "selected_band": self.band if on_drawing else None}

    def _art_editable(self):
        return True

# ___ COLOR CODE ___________________________________________
    @staticmethod
    def _parse_ohms(text):
        m = re.match(r"\s*([\d.,]+)\s*([mkKMG]?)\s*[\u03a9\u2126Rr]?\s*$", str(text))
        if not m:
            return None
        try:
            return Decimal(m.group(1).replace(",", ".")) * SI_PREFIX[m.group(2)]
        except InvalidOperation:
            return None

    @staticmethod
    def _n_bands(entry) -> int:
        """How many bands to draw, 0 if unknown."""
        try:
            n_bands = int(entry.get("bands"))
        except (TypeError, ValueError):
            return 0
        return min(n_bands, 5) if n_bands >= 3 else 0   # 6th band (temp. coefficient) isn't in the data

    def _decode_resistance(self, entry, n_sig) -> tuple[list[int], int] | None:
        """(significant digits, exponent of the multiplier), None if there are no colors for it."""
        ohms = self._parse_ohms(entry.get("resistance", ""))
        if ohms is None:
            return None
        if ohms == 0:
            return [0] * n_sig, 0
        exp = ohms.adjusted() - (n_sig - 1)
        mant = (ohms / Decimal(10) ** exp).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        if mant >= 10 ** n_sig:     # e.g. 99.6 -> 100: shift one decade
            mant //= 10
            exp += 1
        return ([int(c) for c in str(mant)], exp) if -2 <= exp <= 9 else None

    @staticmethod
    def _tolerance(entry) -> float | None:
        m = re.search(r"[\d.]+", str(entry.get("tolerance", "")))
        return float(m.group()) if m else None

    def _band_colors(self, entry) -> list[str | None]:
        """List of color names, one per band (None = no band). [] if it can't be decoded.
        With the cursor on the drawing there is always one item per band, so they can be selected."""
        editing = self.draft is not None and self.draft.on_drawing
        n_bands = self._n_bands_to_edit(entry) if editing else self._n_bands(entry)
        if not n_bands:
            return []
        n_sig = 2 if n_bands <= 4 else 3

        decoded = self._decode_resistance(entry, n_sig)
        colors: list[str | None] = [None] * (n_sig + 1)
        if decoded is not None:
            digits, exp = decoded
            colors = [DIGIT_COLORS[d] for d in digits]
            colors.append("SILVER" if exp == -2 else "GOLD" if exp == -1 else DIGIT_COLORS[exp])
        elif not editing:
            return []

        if n_bands >= 4:
            colors.append(TOLERANCE_COLORS.get(self._tolerance(entry)))     # None: 20% / unknown
        return colors

# ___ EDITING ON THE DRAWING _______________________________
    def _start_action(self, name):
        super()._start_action(name)
        self.band = 0

    def _handle_art_key(self, key):
        n_bands = self._n_bands_to_edit(self._art_entry())
        if key == curses.KEY_LEFT:
            self.band = (self.band - 1) % n_bands
        elif key == curses.KEY_RIGHT:
            self.band = (self.band + 1) % n_bands
        elif key == curses.KEY_UP:
            self._change_band(1)
        elif key == curses.KEY_DOWN:
            self._change_band(-1)
        elif key in (ord("3"), ord("4"), ord("5")):
            self.draft.set_text("bands", chr(key))
            self.band = min(self.band, int(chr(key)) - 1)
        elif key in self.ENTER_KEYS:
            self._handle_draft_movement(curses.KEY_DOWN)
        elif key in (9, curses.KEY_BTAB):
            self._handle_draft_movement(key)

    def _art_hints(self):
        return [("←→", "band"), ("↑↓", "color"), ("enter", "fields"), ("3-5", "bands"), ("esc", "cancel")]

    def _n_bands_to_edit(self, entry) -> int:
        """Like _n_bands but, if unknown, as many as the resistance needs."""
        n_bands = self._n_bands(entry)
        if n_bands:
            return n_bands
        ohms = self._parse_ohms(entry.get("resistance", ""))
        return 5 if ohms and len(ohms.normalize().as_tuple().digits) > 2 else 4

    def _change_band(self, step):
        """Next/previous color for the selected band: rewrites the text of the field it stands for."""
        def following(options, current):
            if current not in options:
                return options[0 if step > 0 else -1]
            return options[(options.index(current) + step) % len(options)]

        entry, set_text = self._art_entry(), self.draft.set_text
        n_bands = self._n_bands_to_edit(entry)
        n_sig = 2 if n_bands <= 4 else 3
        if not self._n_bands(entry):
            set_text("bands", str(n_bands))

        if self.band > n_sig:
            set_text("tolerance", edit_text("tolerance", following(TOLERANCES, self._tolerance(entry))))
            return

        decoded = self._decode_resistance(entry, n_sig)
        digits, exp = decoded or ([1] + [0] * (n_sig - 1), 0)   # no colors yet: start from 10 (or 100) Ω
        if self.band == n_sig:
            exp = following(MULTIPLIERS, exp if decoded else None)
        else:
            # the first digit can't be 0: 04 x10 would be read again as 40 x1
            options = list(range(1 if self.band == 0 else 0, 10))
            digits[self.band] = following(options, digits[self.band] if decoded else None)
        digits[0] = digits[0] or 1      # it was a 0 Ω
        ohms = Decimal(int("".join(map(str, digits)))).scaleb(exp)
        set_text("resistance", edit_text("resistance", float(ohms)))
