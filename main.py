import time
import curses
import os
from state_machine import Application
from graphics.palette import init_colors
import logging

logging.basicConfig(
    filename="debug.log",
    level=logging.DEBUG,
    format="%(filename)s:%(lineno)d %(message)s",
    force=True,
)

os.environ.setdefault("ESCDELAY", "25")

def refresh_screen(synchronized):
    """synchronized: the terminal shows the changes all together, not while they arrive. Otherwise
    the top of a moving book is ahead of the bottom. Terminals that can't do it ignore this."""
    if synchronized: os.write(1, b"\x1b[?2026h")
    curses.doupdate()
    if synchronized: os.write(1, b"\x1b[?2026l")

def main(stdscr):
    logging.debug("---------------- start program ----------------")
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    
    init_colors()
    app = Application(stdscr)
    stdscr.nodelay(True)
    
    

    while app.running:
        refresh_screen(synchronized=app.page_turn is not None)

        key = stdscr.getch()
        app.update(key)

        time.sleep(0.01)

    
    

if __name__ == "__main__":
    curses.wrapper(main)