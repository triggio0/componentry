import curses
import os
import time
from .graphics.palette import init_colors
from .rendering.book_composition import draw_too_small, screen_too_small
from .state_machine import Application

os.environ.setdefault("ESCDELAY", "25")

def refresh_screen(synchronized):
    """synchronized: the terminal shows the changes all together, not while they arrive. Otherwise
    the top of a moving book is ahead of the bottom. Terminals that can't do it ignore this."""
    if synchronized: os.write(1, b"\x1b[?2026h")
    curses.doupdate()
    if synchronized: os.write(1, b"\x1b[?2026l")

def wait_for_space(stdscr) -> bool:
    """While the terminal is too small for the book. False = the user wants to quit."""
    while screen_too_small(stdscr):
        draw_too_small(stdscr)
        curses.doupdate()
        if stdscr.getch() == 27: # esc
            return False
        time.sleep(0.01)
    return True

def main(stdscr):
    try:
        curses.curs_set(0)
    except curses.error:
        pass

    init_colors()
    stdscr.nodelay(True)
    if not wait_for_space(stdscr):
        return
    app = Application(stdscr)

    while app.running:
        refresh_screen(synchronized=app.page_turn is not None)

        key = stdscr.getch()
        if key == curses.KEY_RESIZE and not wait_for_space(stdscr):
            return
        app.update(key)

        time.sleep(0.01)

def run():
    """The componentry command."""
    curses.wrapper(main)
