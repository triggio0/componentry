import curses
import tomllib
from pathlib import Path
from .helpers import draw_2d, safe_addstr

ART_PATH = Path(__file__).resolve().parent.parent / "graphics" / "book_art.toml"

MIN_SCREEN_H, MIN_SCREEN_W = (30, 50)     # smaller than this there is no space for the pages


def generate_book_window(stdscr):
    UPPER_BORDER, LOWER_BORDER, SIDES_BORDER = (4, 3, 5)

    std_h, std_w = stdscr.getmaxyx()
    book_h, book_w = (std_h - (UPPER_BORDER + LOWER_BORDER), std_w - 2*SIDES_BORDER)
    book_y, book_x = (UPPER_BORDER, SIDES_BORDER)
    if book_w % 2 == 1: book_w -=1
    return curses.newwin(book_h, book_w, book_y, book_x)

def generate_tabs_window(book_win):
    book_h, book_w = book_win.getmaxyx()
    tabs_h, tabs_w = (book_h - 2 - 5, 6) # set tabs_w =5 for 3 tabs, =6 for 4
    tabs_y, tabs_x = (2, book_w - tabs_w ) # relative to book
    return book_win.derwin(tabs_h, tabs_w, tabs_y, tabs_x)

def generate_pages_windows(book_win):
    book_h, book_w = book_win.getmaxyx()
    page_h, page_w = (book_h - 6, (book_w - 24)//2 ) # 5 (left pages) + 5 (right pages) + 1 (right padding) + 13 (center)
    l_page_y, l_page_x = (1, 6)
    r_page_y, r_page_x = (1, 6 + page_w + 11)
    l_page_win = book_win.derwin(page_h, page_w, l_page_y, l_page_x)
    r_page_win = book_win.derwin(page_h, page_w, r_page_y, r_page_x)
    return (l_page_win, r_page_win)


def screen_too_small(stdscr) -> bool:
    h, w = stdscr.getmaxyx()
    return h < MIN_SCREEN_H or w < MIN_SCREEN_W

def draw_too_small(stdscr):
    stdscr.erase()
    safe_addstr(stdscr, 0, 0, "Terminal too small: make it larger")
    safe_addstr(stdscr, 1, 0, "[esc] quit")
    stdscr.noutrefresh()


def load_book_art():
    with open(ART_PATH, "rb") as f:
        return tomllib.load(f)
BOOK_ART = load_book_art()
TAB_LINES = BOOK_ART["tab"]["text"].splitlines()

def draw_book(win: curses.window):
    win_height, win_width = win.getmaxyx()
    win_width -= 1 # remove this line if 3 tabs are being used
    if win_width%2 == 0:
        raise Exception("book width not valid!")

    for i in range(4):
        safe_addstr(win, win_height - i - 2, 0, f"{'─'*win_width}")
    safe_addstr(win, 0, 0, f"{'─'*win_width}")
    for h in range(win_height-1):
        safe_addstr(win, h, win_width//2, '│')
        for i in range(5):
            safe_addstr(win, h, i, '│')
            safe_addstr(win, h, win_width - i - 1, '│')
        safe_addstr(win, h, win_width, ' ')

    for el, data in BOOK_ART.items():
        start = (0, 0)
        lines = data["text"].splitlines()
        w, h = (len(lines[0]), len(lines))
        match el:
            case "tl": start = (0, 0)
            case "tc": start = (0, (win_width - w) // 2)
            case "tr": start = (0, win_width - w)
            case "bl": start = (win_height - h, 0)
            case "bc": start = (win_height - h, (win_width - w) // 2)
            case "br": start = (win_height - h, win_width - w)
            case _: continue
        for i, line in enumerate(lines):
            safe_addstr(win, start[0] + i, start[1], line)
            # todo: add color

def draw_tabs(win: curses.window, current_sect: int, SECTIONS):
    MAX_VISIBLE = 4

    n = len(SECTIONS)
    if not 0 <= current_sect < n:
        raise ValueError(f"draw_tabs: invalid current_sect {current_sect}")

    win_height, _ = win.getmaxyx()
    full_h = len(TAB_LINES)
    pitch = full_h - 1
    displayed = min(MAX_VISIBLE, n - current_sect)

    R = max(0, win_height - full_h - (MAX_VISIBLE - 1) * pitch)
    m = n - MAX_VISIBLE
    if m > 0:
        s = min(pitch, R / m) # realistic if tall, spread if short
        top = s * min(current_sect, m) + pitch * max(0, current_sect - m)
    else:
        top = pitch * current_sect
    top = round(top)

    top = max(0, min(top, win_height - full_h - (displayed - 1) * pitch))

    for i in range(displayed - 1, -1, -1):
        y, x = top + i * pitch, i
        draw_2d(win, y, x, TAB_LINES)

        label = SECTIONS[current_sect + i]
        for row, ch in enumerate(label):
            safe_addstr(win, y + 1 + row, x + 1, ch)
