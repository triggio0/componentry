import curses
import re
import time
from ..graphics.palette import Color
from .background import fill_background
from .cover import cover_narrower
from .helpers import safe_addstr

STACK_W = 4         # columns of the pages below, on each side of the top one (see draw_book)
BELOW_PAGE_H = 4    # rows of the book under the bottom edge of the top page

# Stands for the background, while the windows of a cover turn are put together: never on the screen
OUTSIDE = "░"
BOOK = re.compile(f"[^{OUTSIDE}]+")


class PageTurn:
    """A page peeling off from its bottom corner and landing on the other side of the book.

    While it turns, the book is a mix of two drawings: the one before the turn (copied here at
    the start) and the one after it (the book window itself, so it can still change meanwhile).
    Each row of the page is split in two points, here for a turn forward:

        old left page │ old right page / back of the page: new left page / new right page
                                     free                              fold

    The front cover turns in the same way. The closed book is centered though, cover_shift columns
    before the right half of the open one: it's drawn there, and everything slides meanwhile.
    The background stays still: it's drawn once, and in every frame only the book is copied on it.
    """
    DURATION = 0.3      # seconds
    COVER_DURATION = 0.5    # more, because the whole book moves
    FRAME_TIME = 1 / 60
    SLANT = 0.3           # columns the free edge of a row is behind the one of the row below
    SHADOW_W = 2

    def __init__(self, book_win: curses.window, outside, forward: bool, cover_shift: int = 0):
        self.forward = forward
        self.cover_shift = cover_shift      # 0 = the book is open both before and after
        self.duration = self.COVER_DURATION if cover_shift else self.DURATION
        self.start = time.monotonic()
        self.last_frame = 0.0
        self.old = self._window_like(book_win)
        self.frame = self._window_like(book_win)
        if cover_shift:
            self.new = self._window_like(book_win)
            self.output = self._window_like(book_win)
            self.background = self._window_like(book_win)
            fill_background(self.background)
            self.all_outside = self._window_like(book_win)
            h, w = book_win.getmaxyx()
            for y in range(h):
                safe_addstr(self.all_outside, y, 0, OUTSIDE * w)
            self._copy_book(book_win, outside, self.old, cover_shift if forward else 0)
        else:
            book_win.overwrite(self.old)

        book_h, book_w = book_win.getmaxyx()
        self.book_w = book_w
        self.page_h = book_h - BELOW_PAGE_H
        self.left, self.right = (STACK_W, book_w - 2 - STACK_W)     # edges of the open pages
        if cover_shift:
            self.right -= cover_narrower(book_win)
        self.spine = book_w // 2 - 1
        self.full_travel = self.right - self.left

    @staticmethod
    def _window_like(win):
        return curses.newwin(*win.getmaxyx(), *win.getbegyx())

    def draw(self, book_win: curses.window, outside, changed: bool) -> bool:
        """Draws the current frame on top of the book.
        outside: the cells of book_win around the book, as (y, x, width).
        changed: book_win is not the same as in the previous call.
        False = the page has landed, nothing drawn."""
        now = time.monotonic()
        t = (now - self.start) / self.duration
        if t >= 1:
            return False
        if self.cover_shift and changed:
            self._copy_book(book_win, outside, self.new, 0 if self.forward else self.cover_shift)
        if now - self.last_frame < self.FRAME_TIME:
            return True             # too early for a new one: more work for the terminal, for nothing
        self.last_frame = now
        t = t * t * (3 - 2 * t)     # slow - fast - slow

        # the bottom row goes first, the top one is the last to land
        bottom_travel = t * (self.full_travel + self.SLANT * (self.page_h - 1))
        travels = [round(bottom_travel - self.SLANT * (self.page_h - 1 - y)) for y in range(self.page_h + 1)]
        new = self.new if self.cover_shift else book_win
        new.overwrite(self.frame)
        for y in range(self.page_h):
            self._draw_row(new, y, travels[y], travels[y + 1])
        self._draw_below_page(travels[self.page_h])

        screen = self.frame
        if self.cover_shift:
            screen = self.output
            closed = 1 - t if self.forward else t
            self._slide_book(-round(self.cover_shift * closed))
        screen.touchwin()
        screen.noutrefresh()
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

    def _draw_below_page(self, travel):
        """The rows under the page: each half changes when the page leaves it or lands on it."""
        left_changed, right_changed = (travel >= self.full_travel, travel > 0)
        if not self.forward:
            left_changed, right_changed = right_changed, left_changed
        for y in range(self.page_h, self.page_h + BELOW_PAGE_H):
            if not left_changed:
                self._copy(self.old, y, 0, 0, self.spine)
            if not right_changed:
                self._copy(self.old, y, self.spine, self.spine, self.book_w - self.spine)

    def _copy_book(self, book_win, outside, dest, shift):
        """Copies the book shift columns to the right, with OUTSIDE all around it."""
        h, w = book_win.getmaxyx()
        self.all_outside.overwrite(dest)
        book_win.overwrite(dest, 0, 0, 0, shift, h - 1, w - 1)
        for y, x, width in outside:
            safe_addstr(dest, y, x + shift, OUTSIDE * width)

    def _slide_book(self, shift):
        """From the frame to the output, on the background; shift <= 0: columns to the right."""
        self.background.overwrite(self.output)
        for y in range(self.frame.getmaxyx()[0]):
            for part in BOOK.finditer(self.frame.instr(y, 0).decode("utf-8")):
                x = max(part.start(), -shift)
                if x < part.end():
                    self.frame.overwrite(self.output, y, x, y, x + shift, y, part.end() - 1 + shift)

    def _copy(self, source, y, source_x, x, width):
        if width > 0:
            source.overwrite(self.frame, y, source_x, y, x, y, x + width - 1)

    def _shade(self, y, x):
        self.frame.chgat(y, x, self.SHADOW_W, curses.color_pair(Color.DARK))
