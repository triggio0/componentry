import curses
from ..graphics.palette import Color
from .helpers import safe_addstr

QUESTION = "are you sure?"
BUTTONS = ["quit", "cancel"]
GAP = 3         # columns between the buttons
H, W = 8, 31


class QuitPrompt:
    """A box in the middle of the screen, on top of the book."""
    def __init__(self, stdscr: curses.window):
        std_h, std_w = stdscr.getmaxyx()
        h, w = min(H, std_h), min(W, std_w)
        self.win = curses.newwin(h, w, (std_h - h) // 2, (std_w - w) // 2)
        self.selected = BUTTONS.index("cancel")     # so a double [enter] doesn't quit

    def handle_keypress(self, key) -> str | None:
        """The name of the pressed button, None = still to choose."""
        if key == 27: # esc
            return "cancel"
        if key in (10, 13, curses.KEY_ENTER):
            return BUTTONS[self.selected]
        if key == curses.KEY_LEFT:
            self.selected = max(0, self.selected - 1)
        elif key == curses.KEY_RIGHT:
            self.selected = min(len(BUTTONS) - 1, self.selected + 1)
        return None

    def draw(self):
        h, w = self.win.getmaxyx()
        self.win.erase()
        safe_addstr(self.win, 0, 0, f".{'─' * (w - 2)}.")
        for y in range(1, h - 1):
            safe_addstr(self.win, y, 0, f"│{' ' * (w - 2)}│")
        safe_addstr(self.win, h - 1, 0, f"`{'─' * (w - 2)}'")

        safe_addstr(self.win, 2, (w - len(QUESTION)) // 2, QUESTION, Color.BASE)
        x = (w - sum(len(name) + 4 for name in BUTTONS) - GAP * (len(BUTTONS) - 1)) // 2
        for i, name in enumerate(BUTTONS):
            line = "─" * (len(name) + 2)
            safe_addstr(self.win, 4, x, f".{line}.", Color.BASE)
            safe_addstr(self.win, 5, x, f"│{' ' * len(line)}│", Color.BASE)
            safe_addstr(self.win, 6, x, f"`{line}'", Color.BASE)
            safe_addstr(self.win, 5, x + 1, f" {name} ", Color.HEADER_SELECTED if i == self.selected else Color.BASE)
            x += len(name) + 4 + GAP

        self.win.touchwin()     # whatever was drawn meanwhile stays below
        self.win.noutrefresh()
