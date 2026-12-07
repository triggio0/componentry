import curses
from enum import IntEnum


class Color(IntEnum):
    BASE            = 1
    DARK            = 2
    ROW_EVEN        = 3
    ROW_ODD         = 4
    ROW_SELECTED    = 5
    HEADER          = 6
    HEADER_SELECTED = 7
    SEARCH_TEXT     = 8
    SEARCH_HINT     = 9

_PALETTE = {
    Color.BASE:             (-1,  -1),
    Color.DARK:             (240, -1),
    Color.ROW_EVEN:         (-1,  238),
    Color.ROW_ODD:          (-1,  -1),
    Color.ROW_SELECTED:     (235, 252),
    Color.HEADER:           (-1,  -1),
    Color.HEADER_SELECTED:  (235, 252),
    Color.SEARCH_TEXT:      (-1,  238),
    Color.SEARCH_HINT:      (240, -1),
}


def init_colors():
    curses.start_color()
    curses.use_default_colors()
    for color, (fg, bg) in _PALETTE.items():
        curses.init_pair(color.value, fg, bg)