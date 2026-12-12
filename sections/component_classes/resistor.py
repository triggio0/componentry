import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from ..base import Section
from rendering.helpers import draw_2d, safe_addstr
from graphics.palette import Color

DIGIT_COLORS = ["BLACK", "BROWN", "RED", "ORANGE", "YELLOW",
                "GREEN", "BLUE", "VIOLET", "GREY", "WHITE"]
TOLERANCE_COLORS: dict[float, str] = {1: "BROWN", 2: "RED", 0.5: "GREEN", 0.25: "BLUE",
                                      0.1: "VIOLET", 0.05: "GREY", 5: "GOLD", 10: "SILVER"}  # 20% = no band
SI_PREFIX = {"": Decimal(1), "m": Decimal("0.001"), "k": Decimal(1000),
             "K": Decimal(1000), "M": Decimal(10**6), "G": Decimal(10**9)}

COLOR_ABBR = {"BLACK": "BLK", "BROWN": "BRN", "RED": "RED", "ORANGE": "ORG",
              "YELLOW": "YEL", "GREEN": "GRN", "BLUE": "BLU", "VIOLET": "VIO",
              "GREY": "GRY", "WHITE": "WHT", "GOLD": "GLD", "SILVER": "SLV"}

BAND_TALL  = "╥║║║║║╨"   # 7 rows: the full height of the body (rounded ends)
BAND_SHORT = "╥║║║╨"     # 5 rows: the straight middle part (starts 1 row down)

# Geometry of the art (columns relative to the art's left edge).
# One tall band per end, every other band is short and spread over the middle.
LEFT_COL, RIGHT_COL = 9, 31      # tall bands, centered on the end caps (mirrored in a 41-wide art)
MID_START, MID_END = 12, 28      # short bands are placed between these columns
LABEL_LEN = 3

# Vertical placement
ART_VERTICAL_BIAS = 0.4          # 0 = right below the title, 1 = right above the datasheet


class Resistor(Section):
    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.columns = [("id", 5, 1), ("resistance", 12, 3), ("tolerance", 11, 15), ('power', 7, 5),
                        ("bands", 7, 6), ("smd", 6, 7), ("package", 10, 8), ("notes", 20, 9), ("qty", 5, 2)]
        self.do_checks()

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

    def _band_colors(self, entry) -> list[str | None]:
        """List of color names, one per band (None = no band). [] if it can't be decoded."""
        try:
            n_bands = int(entry.get("bands"))
        except (TypeError, ValueError):
            return []
        if n_bands < 3:
            return []
        n_bands = min(n_bands, 5)       # 6th band (temp. coefficient) isn't in the data
        n_sig = 2 if n_bands <= 4 else 3

        ohms = self._parse_ohms(entry.get("resistance", ""))
        if ohms is None:
            return []
        if ohms == 0:
            digits, exp = [0] * n_sig, 0
        else:
            exp = ohms.adjusted() - (n_sig - 1)
            mant = (ohms / Decimal(10) ** exp).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            if mant >= 10 ** n_sig:     # e.g. 99.6 -> 100: shift one decade
                mant //= 10
                exp += 1
            digits = [int(c) for c in str(mant)]
        if not -2 <= exp <= 9:
            return []

        colors: list[str | None] = [DIGIT_COLORS[d] for d in digits]
        colors.append("SILVER" if exp == -2 else "GOLD" if exp == -1 else DIGIT_COLORS[exp])

        if n_bands >= 4:
            m = re.search(r"[\d.]+", str(entry.get("tolerance", "")))
            tol = float(m.group()) if m else None
            colors.append(TOLERANCE_COLORS.get(tol) if tol is not None else None)   # None: 20% / unknown
        return colors

# ___ LAYOUT _______________________________________________
    @staticmethod
    def _band_layout(colors: list[str | None]) -> list[tuple[int, str, str | None]]:
        """[(column, "tall"/"short", color name)]: first band left, last band right,
        everything in between spread evenly across the middle."""
        if not colors:
            return []
        middle = colors[1:-1]
        k = len(middle)
        layout: list[tuple[int, str, str | None]] = [(LEFT_COL, "tall", colors[0])]
        for i, name in enumerate(middle):
            col = MID_START + round((i + 1) * (MID_END - MID_START) / (k + 1))
            layout.append((col, "short", name))
        layout.append((RIGHT_COL, "tall", colors[-1]))
        return layout

    def _art_y(self, win, art_h, entry):
        """Top row of the art: below the title on small pages, further down on large ones."""
        page_h, page_w = win.getmaxyx()
        title_h = len(self.large_word["text"].splitlines())
        min_y = 1 + title_h + 1

        block_h = art_h + LABEL_LEN                     # art + labels hanging under the tall bands
        datasheet_h = 0
        datasheet_w = page_w - 2 * self.DATASHEET_SIDES_BORDER
        if entry is not None and datasheet_w >= self.DATASHEET_MIN_WIDTH:
            datasheet_h = len(self._layout_datasheet(entry, datasheet_w)) + self.DATASHEET_LOWER_BORDER

        max_y = page_h - datasheet_h - block_h - 1
        free = max(0, max_y - min_y)
        return min_y + int(free * ART_VERTICAL_BIAS)

# ___ DRAWING ______________________________________________
    def draw_art(self, win):
        lines = self.component_art["text"].splitlines()
        if not lines:
            return
        art_h, art_w = len(lines), max(len(l) for l in lines)
        page_h, page_w = win.getmaxyx()

        entry = self._datasheet_entry()                 # the selected resistor
        y = self._art_y(win, art_h, entry)
        self._art_bottom = y + art_h + LABEL_LEN
        x = max(0, (page_w - art_w) // 2)
        draw_2d(win, y, x, lines)

        if entry is None:
            return
        for col, kind, name in self._band_layout(self._band_colors(self._art_entry())):
            if name is None:
                continue
            color = getattr(Color, name, Color.BASE)    # falls back if the color doesn't exist
            glyphs, y_off = (BAND_TALL, 0) if kind == "tall" else (BAND_SHORT, 1)

            for i, ch in enumerate(glyphs):             # the band
                safe_addstr(win, y + y_off + i, x + col, ch, color)

            label_y = y + y_off + len(glyphs)           # label: one letter per row, just below the band
            for i, ch in enumerate(COLOR_ABBR[name]):
                safe_addstr(win, label_y + i, x + col, ch, color)