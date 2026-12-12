import curses
from rendering.book_composition import generate_book_window, generate_tabs_window, generate_pages_windows, draw_book, draw_tabs
from rendering.page_turn import PageTurn
from sections.base import Pages
from sections.all_sections import create_section
from database import Database



class Application:

    SECTION_KEYS = ["cvr", "idx", "res", "cap", "ind", "dio", "led", "bjt", "mos", "rly", "fus", "pot", "msc"] # todo: remove?

# resistors
# capacitors
# inductors
# diodes
# LEDs
# BJTs
# MOSFETs
# relays
# potentiometers
# miscellaneous

    def __init__(self, stdscr):

        # graphics
        self.stdscr = stdscr
        self._build_screen()

        # state
        self.current_section_indx = 0

        db = Database()

        # sections
        self.sections = {key: create_section(key, db, self.pages_win) for key in self.SECTION_KEYS}
        

    @property
    def current_section(self):
        return self.sections[self.SECTION_KEYS[self.current_section_indx]]

    def _go_to_section(self, indx: int):
        if indx < 0 : indx = 0
        elif indx > (len(self.SECTION_KEYS) - 1): indx = len(self.SECTION_KEYS) - 1
        if indx == self.current_section_indx: return
        if not self.chrome_dirty:   # otherwise the current section is not on the screen yet
            self.page_turn = PageTurn(self.book_win, forward=indx > self.current_section_indx)
        self.current_section_indx = indx
        self.chrome_dirty = True



    def _build_screen(self):
        self.book_win = generate_book_window(self.stdscr)
        self.tabs_win = generate_tabs_window(self.book_win)
        self.pages_win = Pages(generate_pages_windows(self.book_win))
        self.page_turn: PageTurn | None = None  # only while a page is turning
        self.chrome_dirty = True


    # def update(self, keypress):
        # if keypress == -1:
        #     pass
        # elif keypress == curses.KEY_RESIZE:
        #     self.stdscr.clear()
        #     self._build_screen()
        #     self.stdscr.noutrefresh()
        # elif self.current_section.typing:
        #     self.current_section.handle_keypress(keypress)
        # elif keypress == ord('a'):
        #     self._go_to_section(self.current_section_indx - 1)
        # elif keypress == ord('d'):
        #     self._go_to_section(self.current_section_indx + 1)
        # else:
        #     self.current_section.handle_keypress(keypress)
    def update(self, keypress):
        section = self.current_section

        if keypress == -1:
            pass
        elif keypress == curses.KEY_RESIZE:
            self.stdscr.clear()
            self._build_screen()
            self.stdscr.noutrefresh()
        elif not section.captures_keys and keypress == ord('a'):
            self._go_to_section(self.current_section_indx - 1)
        elif not section.captures_keys and keypress == ord('d'):
            self._go_to_section(self.current_section_indx + 1)

        self.current_section.handle_keypress(keypress)
        self._render()
        
        

        self._render()

    def _render(self):
        drew = False

        if self.chrome_dirty:
            draw_book(self.book_win)
            draw_tabs(self.tabs_win, self.current_section_indx, self.SECTION_KEYS)
            self.chrome_dirty = False
            self.current_section.dirty = True
            drew = True

        if self.current_section.dirty:
            self.current_section.draw(self.pages_win)
            drew = True

        if self.page_turn is not None:
            if self.page_turn.draw(self.book_win):
                return
            self.page_turn = None
            self.book_win.touchwin()    # the turning page was on top of it
            drew = True

        if drew:
            self.book_win.noutrefresh()
            self.tabs_win.noutrefresh()
            self.pages_win.left.noutrefresh()
            self.pages_win.right.noutrefresh()
            

        



        

