"""The closed book. It is a bit narrower than the right half of the open one (see draw_book): when it
opens, the front cover turns around the spine and becomes the left page (see PageTurn)."""
import curses
import textwrap
from graphics.palette import Color
from sections.helpers import LARGE_WORDS
from .component_drawings import get_drawing
from .helpers import draw_2d, safe_addstr

TITLE = LARGE_WORDS["cvr"]["text"].splitlines()
PLAIN_TITLE = "My Componentry Book"   # when there is no space for the large one
FOOTER = [("[d] next page", Color.SEARCH_HINT),
          ("[esc] quit", Color.SEARCH_HINT)]
FOOTER_H = len(FOOTER) + 2          # with an empty row above and one below
NARROWER = 10                       # columns less than a page, only because it looks better
MIN_W = 25                          # not narrower than this, if the page isn't either
SIDE_W = 2                          # columns of the pages visible on the right of the cover
BELOW_H = 3                         # rows of the pages visible under it


def _front_size(book_win) -> tuple[int, int]:
    """(h, w) of the front cover."""
    book_h, book_w = book_win.getmaxyx()
    return book_h - 4, book_w // 2 - 4 - cover_narrower(book_win)

def cover_narrower(book_win) -> int:
    """Columns between the edge of the cover and the one of the pages, when the book opens."""
    page_w = book_win.getmaxyx()[1] // 2 - 4
    title_w = max(map(len, TITLE), default=0) + 5       # with the borders and an empty column on each side
    for min_w in (title_w, MIN_W):      # if the large title fits in the page, it must fit here too
        if page_w >= min_w:
            return min(NARROWER, page_w - min_w)
    return 0

def _cover_x(book_win) -> int:
    """The closed book is centered."""
    return (book_win.getmaxyx()[1] - _front_size(book_win)[1] - SIDE_W) // 2

def cover_shift(book_win) -> int:
    """Columns between the closed book and the right half of the open one."""
    spine = book_win.getmaxyx()[1] // 2 - 1
    return spine - _cover_x(book_win)


def draw_cover(win: curses.window):
    h, w = _front_size(win)
    x = _cover_x(win)
    draw_2d(win, 0, x, _book_lines(h, w))

    inner_y, inner_x, inner_h, inner_w = (1, x + 2, h - 2, w - 3)
    if inner_h > 2 * FOOTER_H:      # otherwise only the title
        inner_h -= FOOTER_H
        _draw_footer(win, inner_y + inner_h + 1, inner_x, inner_w)

    blocks = _choose_blocks(inner_h, inner_w)
    free = inner_h - sum(block_h for block_h, _, _ in blocks)
    margin = max(0, free // (len(blocks) + 1))
    gap = (free - 2 * margin) // max(1, len(blocks) - 1)

    y = inner_y + margin
    for block_h, block_w, draw in blocks:
        draw(win, y, inner_x + (inner_w - block_w + 1) // 2)
        y += block_h + gap

def _draw_footer(win, y, x, w):
    for row, (text, color) in enumerate(FOOTER):
        if len(text) <= w:
            safe_addstr(win, y + row, x + (w - len(text) + 1) // 2, text, color)

def _book_lines(h, w) -> list[str]:
    inner_w = w - 3
    side = ["", "\\", "│\\"] + ["││"] * (h - 3)     # the pages, next to each row of the cover
    front = ["┌┌" + "─" * inner_w + "."]
    front += ["││" + " " * inner_w + "│"] * (h - 2)
    front += ["/└" + "─" * inner_w + "'"]
    below = ["|" + "─" * (w - 2) + "\\││",
             "|" + "─" * (w - 1) + "\\│",
             "\\" + "─" * (w - 1) + " \\"]
    return [row + pages for row, pages in zip(front, side)] + below

def _choose_blocks(inner_h, inner_w) -> list[tuple]:
    """What to draw on the cover from top to bottom, as (h, w, draw function):
    the first combination that fits."""
    def text_block(lines):
        return len(lines), max(map(len, lines), default=0), lambda win, y, x: draw_2d(win, y, x, lines)

    led = get_drawing("led")
    led_block = (led.h, led.w, led.draw)
    large = text_block(TITLE)
    plain = text_block([line.center(inner_w) for line in textwrap.wrap(PLAIN_TITLE, max(1, inner_w))])

    for blocks in ([large, led_block], [large], [plain, led_block]):
        if sum(h for h, _, _ in blocks) + len(blocks) - 1 <= inner_h and max(w for _, w, _ in blocks) <= inner_w:
            return blocks
    return [plain]
