"""The pattern behind the book: random ASCII characters."""
import curses
import random
from functools import lru_cache
from ..graphics.palette import Color
from .helpers import safe_addstr

ENABLED = True
DENSITY = 0.4       # how many of the cells have a character, from 0 to 1
CHARS = "..................,,,,,,,,,:::::;;;;'`\"~^+=*****%&@#$"
MAX_W = 1000        # columns of the widest screen


@lru_cache(maxsize=None)
def _row(y) -> str:
    """The pattern in a row of the screen: random, but always the same for that row."""
    rng = random.Random(y)
    return "".join(rng.choice(CHARS) if rng.random() < DENSITY else " " for _ in range(MAX_W))

def _draw_pattern(win, y, x, w):
    """It depends on the position on the screen, so all the windows show parts of the same pattern."""
    win_y, win_x = win.getbegyx()
    safe_addstr(win, y, x, _row(win_y + y)[win_x + x:win_x + x + w], Color.BACKGROUND)

def fill_background(win: curses.window):
    win.erase()
    if ENABLED:
        h, w = win.getmaxyx()
        for y in range(h):
            _draw_pattern(win, y, 0, w)

def draw_around_book(win: curses.window) -> list[tuple[int, int, int]]:
    """Only where there is no book, which must be already drawn: the cells with nothing on their
    left, on their right or above them. Returns where they are, as (y, x, width)."""
    h, w = win.getmaxyx()
    areas = []
    free_above = [True] * w
    for y in range(h):
        row = win.instr(y, 0).decode("utf-8").ljust(w)
        free_above = [free and ch == " " for free, ch in zip(free_above, row)]
        left = len(row) - len(row.lstrip())
        right = len(row.rstrip())
        start = None
        for x in range(w + 1):
            outside = x < w and (x < left or x >= right or free_above[x])
            if outside and start is None:
                start = x
            elif not outside and start is not None:
                areas.append((y, start, x - start))
                start = None
    if ENABLED:
        for area in areas:
            _draw_pattern(win, *area)
    return areas
