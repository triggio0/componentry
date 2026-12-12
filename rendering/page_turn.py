import curses
import time
from graphics.palette import Color
from .helpers import safe_addstr

STACK_W = 4         # columns of the pages below, on each side of the top one (see draw_book)
BELOW_PAGE_H = 4    # rows of the book under the bottom edge of the top page


class PageTurn:
    """A page peeling off from its bottom corner and landing on the other side of the book.

    While it turns, the book is a mix of two drawings: the one before the turn (copied here at
    the start) and the one after it (the book window itself, so it can still change meanwhile).
    Each row of the page is split in two points, here for a turn forward:

        old left page │ old right page / back of the page: new left page / new right page
                                     free                              fold
    """
    DURATION = 0.3      # seconds
    SLANT = 0.3           # columns the free edge of a row is behind the one of the row below
    SHADOW_W = 2

    def __init__(self, book_win: curses.window, forward: bool):
        self.forward = forward
        self.start = time.monotonic()
        self.old = self._window_like(book_win)
        self.frame = self._window_like(book_win)
        book_win.overwrite(self.old)

        book_h, book_w = book_win.getmaxyx()
        self.book_w = book_w
        self.page_h = book_h - BELOW_PAGE_H
        self.left, self.right = (STACK_W, book_w - 2 - STACK_W)     # edges of the open pages
        self.full_travel = self.right - self.left

    @staticmethod
    def _window_like(win):
        return curses.newwin(*win.getmaxyx(), *win.getbegyx())

    def draw(self, book_win: curses.window) -> bool:
        """Draws the current frame on top of the book. False = the page has landed, nothing drawn."""
        t = (time.monotonic() - self.start) / self.DURATION
        if t >= 1:
            return False
        t = t * t * (3 - 2 * t)     # slow - fast - slow

        # the bottom row goes first, the top one is the last to land
        bottom_travel = t * (self.full_travel + self.SLANT * (self.page_h - 1))
        travels = [round(bottom_travel - self.SLANT * (self.page_h - 1 - y)) for y in range(self.page_h + 1)]
        book_win.overwrite(self.frame)
        for y in range(self.page_h):
            self._draw_row(book_win, y, travels[y], travels[y + 1])

        self.frame.touchwin()
        self.frame.noutrefresh()
        return True

    def _draw_row(self, new, y, travel, travel_below):
        """travel = columns covered by the free edge. The frame already contains the new book."""
        if travel >= self.full_travel:
            return                                                  # landed
        if travel <= 0:
            self._copy(self.old, y, 0, 0, self.book_w)              # not lifted yet
            return

        if self.forward:
            free, fold = (self.right - travel, self.right - travel // 2)
            self._copy(self.old, y, 0, 0, free)
            self._copy(new, y, self.left, free, fold - free + 1)
            self._shade(y, free - self.SHADOW_W)
            self._shade(y, fold + 1)
        else:
            free, fold = (self.left + travel, self.left + travel // 2)
            self._copy(self.old, y, free + 1, free + 1, self.book_w - free - 1)
            self._copy(new, y, self.right - (free - fold), fold, free - fold + 1)
            self._shade(y, free + 1)
            self._shade(y, fold - self.SHADOW_W)

        if y > 0:   # the first row already has the top edge of the page
            slanted = "/" if self.forward else "\\"
            safe_addstr(self.frame, y, free, slanted if travel_below != travel else "│")
            safe_addstr(self.frame, y, fold, slanted if travel_below // 2 != travel // 2 else "│")

    def _copy(self, source, y, source_x, x, width):
        if width > 0:
            source.overwrite(self.frame, y, source_x, y, x, y, x + width - 1)

    def _shade(self, y, x):
        self.frame.chgat(y, x, self.SHADOW_W, curses.color_pair(Color.DARK))
