import textwrap
from dataclasses import dataclass
from typing import Callable
from ..graphics.palette import Color
from ..rendering.helpers import safe_addstr


@dataclass
class Option:
    label: str
    action: Callable[[], None]
    detail: str = ""        # shown on the right


class Menu:
    """A title, some lines of text and a list of options to choose from."""
    MIN_OPTIONS = 3         # visible ones: if there is no space, the text is cut before them

    def __init__(self, title: str, options: list[Option], lines: list[tuple[str, int]] = [], selected=0):
        self.title = title
        self.options = options
        self.lines = lines          # (text, color)
        self.selected = selected
        self.details_title = ""     # what the details are, above them

    def move(self, step):
        if self.options:
            self.selected = (self.selected + step) % len(self.options)

    def draw(self, win, y, x, h, w, active) -> int:
        """Uses at most h rows; returns the first free one. active: the cursor is here."""
        if h <= 0 or w <= 0:
            return y
        bottom = y + h
        safe_addstr(win, y, x, self.title[:w], Color.BASE)
        if len(self.title) + len(self.details_title) < w:
            safe_addstr(win, y, x + w - len(self.details_title), self.details_title, Color.BASE)
        y += 2 if h > self.MIN_OPTIONS + 2 else 1

        lines = wrap_lines(self.lines, w)
        if lines:
            room = max(0, bottom - y - min(len(self.options), self.MIN_OPTIONS) - 1)
            if len(lines) > room:
                hidden = len(lines) - max(0, room - 1)
                lines = lines[:max(0, room - 1)] + [(f"... {hidden} more lines", Color.DARK)][:room]
            for text, color in lines:
                safe_addstr(win, y, x, text, color)
                y += 1
            y += 1 if lines else 0

        return self._draw_options(win, y, x, bottom - y, w, active)

    def _draw_options(self, win, y, x, h, w, active) -> int:
        n = len(self.options)
        if h <= 0:
            return y
        visible = min(n, h)
        first = max(0, min(self.selected - visible // 2, n - visible))     # scrolls if they don't fit
        for i in range(first, first + visible):
            option = self.options[i]
            label, detail = option.label[:w], option.detail
            # as in the datasheet: the selected one is bright, the others are dark
            if active:
                text_color = filler_color = Color.BASE if i == self.selected else Color.DARK
            else:
                text_color, filler_color = Color.BASE, Color.DARK
            filler_w = w - len(label) - len(detail) - 2
            if detail and filler_w >= 1:
                safe_addstr(win, y, x + len(label) + 1, "_" * filler_w, filler_color)
                safe_addstr(win, y, x + w - len(detail), detail, text_color)
            safe_addstr(win, y, x, label, text_color)
            y += 1
        return y


class TextInput(Menu):
    """A text to type instead of the options."""
    def __init__(self, title, action: Callable[[str], None], lines=[]):
        super().__init__(title, [], lines)
        self.action = action
        self.text = ""

    def _draw_options(self, win, y, x, h, w, active) -> int:
        if h <= 0:
            return y
        text = self.text if len(self.text) < w else "…" + self.text[len(self.text) - w + 2:]
        safe_addstr(win, y, x, text.ljust(w), Color.SEARCH_TEXT)
        safe_addstr(win, y, x + len(text), " ", Color.HEADER_SELECTED)      # cursor
        return y + 1


def wrap_lines(lines, w) -> list[tuple[str, int]]:
    """The lines that don't fit continue on the next row, with the same indentation."""
    wrapped = []
    for text, color in lines:
        indent = " " * (len(text) - len(text.lstrip()))
        wrapped += [(part, color) for part in textwrap.wrap(text, w, subsequent_indent=indent)]
    return wrapped
