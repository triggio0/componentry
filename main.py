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

def main(stdscr):
    logging.debug("---------------- start program ----------------")
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    
    init_colors()
    app = Application(stdscr)
    stdscr.nodelay(True)
    
    

    while True:
        curses.doupdate()

        key = stdscr.getch()
        app.update(key)

        time.sleep(0.01)

    
    

if __name__ == "__main__":
    curses.wrapper(main)