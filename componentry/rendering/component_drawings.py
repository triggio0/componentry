"""The drawings in graphics/components_art.toml. They know nothing about the components: a section
asks for one by name (get_drawing) and can pass it some details, such as the colors of the bands."""
import tomllib
from pathlib import Path
from ..graphics.palette import Color
from .helpers import draw_2d, draw_transparent, safe_addstr

ART_PATH = Path(__file__).resolve().parent.parent / "graphics" / "components_art.toml"

COLOR_ABBR = {"BLACK": "BLK", "BROWN": "BRN", "RED": "RED", "ORANGE": "ORG",
              "YELLOW": "YEL", "GREEN": "GRN", "BLUE": "BLU", "VIOLET": "VIO",
              "GREY": "GRY", "WHITE": "WHT", "GOLD": "GLD", "SILVER": "SLV"}


class Drawing:
    def __init__(self, art: dict):
        self.lines = self._lines(art)
        self.h = len(self.lines)        # rows needed, also counting what is added around the art
        self.w = max((len(line) for line in self.lines), default=0)
        self.text_area = art.get("text_area")       # [row, column, height, width]

    @staticmethod
    def _lines(art) -> list[str]:
        """[] if it's still to be drawn."""
        return art["text"].splitlines() if art["text"].strip() else []

    def draw(self, win, y, x, printed=(), **details):
        """printed: texts written on the component, see _fit_printed.
        The details that a drawing doesn't use are ignored."""
        draw_2d(win, y, x, self.lines)
        if not self.text_area:
            return
        row, col, h, w = self.text_area
        rows = self._fit_printed([text for text in printed if text], h, w)
        for i, text in enumerate(rows, start=(h - len(rows)) // 2):
            safe_addstr(win, y + row + i, x + col + (w - len(text)) // 2, text, Color.BASE)

    @staticmethod
    def _fit_printed(texts, h, w) -> list[str]:
        """One text per row or, if the rows are not enough, more texts in the same one.
        What doesn't fit is left out."""
        texts = [text for text in texts if len(text) <= w]
        if len(texts) <= h:
            return texts
        rows = [""]
        for text in texts:
            if len(f"{rows[-1]} {text}") <= w:
                rows[-1] = f"{rows[-1]} {text}".strip()
            elif len(rows) < h:
                rows.append(text)
        return rows


class Axial(Drawing):
    """Can have color bands: one tall band per end, the others are short and spread over the middle."""
    BAND_TALL  = "╥║║║║║╨"   # 7 rows: the full height of the body (rounded ends)
    BAND_SHORT = "╥║║║╨"     # 5 rows: the straight middle part (starts 1 row down)
    LABEL_LEN = 3

    # columns relative to the art's left edge
    LEFT_COL, RIGHT_COL = 9, 31      # tall bands, centered on the end caps (mirrored in a 41-wide art)
    MID_START, MID_END = 12, 28      # short bands are placed between these columns

    def __init__(self, art):
        super().__init__(art)
        self.h += self.LABEL_LEN        # the labels hang under the tall bands

    def _band_layout(self, colors: list[str | None]) -> list[tuple[int, str, str | None]]:
        """[(column, "tall"/"short", color name)]: first band left, last band right,
        everything in between spread evenly across the middle."""
        if not colors:
            return []
        middle = colors[1:-1]
        k = len(middle)
        layout: list[tuple[int, str, str | None]] = [(self.LEFT_COL, "tall", colors[0])]
        for i, name in enumerate(middle):
            col = self.MID_START + round((i + 1) * (self.MID_END - self.MID_START) / (k + 1))
            layout.append((col, "short", name))
        layout.append((self.RIGHT_COL, "tall", colors[-1]))
        return layout

    def draw(self, win, y, x, bands=(), selected_band=None, **details):
        """bands: color names, None = no band. selected_band: index of the one being edited, if any;
        in that case the missing ones are drawn too, in grey."""
        super().draw(win, y, x)
        for n, (col, kind, name) in enumerate(self._band_layout(list(bands))):
            if name is None and selected_band is None:
                continue
            # falls back if the color doesn't exist; grey outline: a band without a color
            color = getattr(Color, name, Color.BASE) if name else Color.DARK
            glyphs, y_off = (self.BAND_TALL, 0) if kind == "tall" else (self.BAND_SHORT, 1)

            for i, ch in enumerate(glyphs):             # the band
                safe_addstr(win, y + y_off + i, x + col, ch, color)

            selected = n == selected_band
            label_y = y + y_off + len(glyphs)           # label: one letter per row, just below the band
            for i, ch in enumerate(COLOR_ABBR[name] if name else "---"):
                safe_addstr(win, label_y + i, x + col, ch, Color.HEADER_SELECTED if selected else color)
            if selected:
                safe_addstr(win, y + y_off - 1, x + col, "^", Color.BASE)
                safe_addstr(win, label_y + self.LABEL_LEN, x + col, "v", Color.BASE)


class Led(Drawing):
    """A shell with the electrodes inside, which have the color of the light."""
    INSIDE_Y, INSIDE_X = 1, 3       # relative to the shell
    LIGHTS = {"red": Color.RED, "orange": Color.ORANGE, "amber": Color.ORANGE, "yellow": Color.YELLOW,
              "green": Color.GREEN, "blue": Color.BLUE, "white": Color.WHITE,
              "violet": Color.VIOLET, "purple": Color.VIOLET, "uv": Color.VIOLET, "ir": Color.INFRARED}

    def __init__(self, art):
        super().__init__(art["shell"])
        self.inside = self._lines(art["inside"])

    def draw(self, win, y, x, light="", **details):
        """light: the name of the color, also with other words ('warm white')."""
        super().draw(win, y, x)
        color = next((self.LIGHTS[word] for word in light.lower().split() if word in self.LIGHTS), Color.BASE)
        for row, line in enumerate(self.inside):
            draw_transparent(win, y + self.INSIDE_Y + row, x + self.INSIDE_X, line, color)


# the drawings that are more than a text
SPECIAL = {"axial": Axial, "led": Led}

def load_drawings() -> dict[str, Drawing]:
    with open(ART_PATH, "rb") as f:
        return {name: SPECIAL.get(name, Drawing)(art) for name, art in tomllib.load(f).items()}
DRAWINGS = load_drawings()
NO_DRAWING = Drawing({"text": ""})

def get_drawing(name: str | None) -> Drawing:
    """An empty one if there is no drawing with that name."""
    return DRAWINGS.get(name, NO_DRAWING)
