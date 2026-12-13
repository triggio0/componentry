import curses

def safe_addstr(win, y, x, s, color= 0):
    h, w = win.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    if x < 0:
        s, x = s[-x:], 0
    s = s[: w - x]
    try:
        win.addstr(y, x, s, curses.color_pair(color))
    except curses.error:
        pass

def draw_transparent(win, y, x, line, color=0):
    for dx, ch in enumerate(line):
        if ch != " ":
            safe_addstr(win, y, x + dx, ch, color)

def draw_2d(win, y, x, lines):
    for row, line in enumerate(lines):
        safe_addstr(win, y + row, x, line)
