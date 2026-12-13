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
    BACKGROUND      = 10

    BLACK           = 101
    BROWN           = 102
    RED             = 103
    ORANGE          = 104
    YELLOW          = 105
    GREEN           = 106
    BLUE            = 107
    VIOLET          = 108
    GREY            = 109
    WHITE           = 110
    GOLD            = 111
    SILVER          = 112
    INFRARED        = 113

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
    Color.BACKGROUND:       (238, -1),

    Color.BLACK:            (16,  -1),
    Color.BROWN:            (130, -1),
    Color.RED:              (196, -1),
    Color.ORANGE:           (208, -1),
    Color.YELLOW:           (226, -1),
    Color.GREEN:            (46,  -1),
    Color.BLUE:             (21,  -1),
    Color.VIOLET:           (129, -1),
    Color.GREY:             (245, -1),
    Color.WHITE:            (255, -1),
    Color.GOLD:             (178, -1),
    Color.SILVER:           (250, -1),
    Color.INFRARED:         (88,  -1),
}


def init_colors():
    curses.start_color()
    curses.use_default_colors()
    for color, (fg, bg) in _PALETTE.items():
        curses.init_pair(color.value, fg, bg)
