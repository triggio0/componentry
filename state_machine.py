import curses
from rendering.book_composition import generate_book_window, generate_tabs_window, generate_pages_windows, draw_book, draw_tabs
from rendering.background import fill_background, draw_around_book
from rendering.cover import draw_cover, cover_shift
from rendering.page_turn import PageTurn
from rendering.quit_prompt import QuitPrompt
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

        self.running = True     # False = the user wants to quit
        self.quit_prompt: QuitPrompt | None = None      # only while it's open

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
        self.current_section.on_leave()
        was_cover, forward = (self.current_section.is_cover, indx > self.current_section_indx)
        self.current_section_indx = indx
        if not self.chrome_dirty:   # otherwise the previous section is not on the screen yet
            shift = cover_shift(self.book_win) if was_cover or self.current_section.is_cover else 0
            self.page_turn = PageTurn(self.book_win, self.outside, forward, shift)
        self.chrome_dirty = True



    def _build_screen(self):
        fill_background(self.stdscr)
        self.stdscr.noutrefresh()
        self.book_win = generate_book_window(self.stdscr)
        self.tabs_win = generate_tabs_window(self.book_win)
        self.pages_win = Pages(generate_pages_windows(self.book_win))
        self.page_turn: PageTurn | None = None  # only while a page is turning
        self.outside = []       # the cells of book_win around the book, see draw_around_book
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
        if self.quit_prompt is not None and keypress not in (-1, curses.KEY_RESIZE):
            self._handle_quit_prompt_key(keypress)
            keypress = -1       # nothing else gets it

        section = self.current_section

        if keypress == -1:
            pass
        elif keypress == curses.KEY_RESIZE:
            self.stdscr.clear()
            self._build_screen()
            self.stdscr.noutrefresh()
            if self.quit_prompt is not None:
                self.quit_prompt = QuitPrompt(self.stdscr)      # in the new center
        elif keypress == 27 and not section.uses_esc:
            self.quit_prompt = QuitPrompt(self.stdscr)
        elif not section.captures_keys and keypress == ord('a'):
            self._go_to_section(self.current_section_indx - 1)
        elif not section.captures_keys and keypress == ord('d'):
            self._go_to_section(self.current_section_indx + 1)

        section = self.current_section
        section.handle_keypress(keypress)
        if section.go_to is not None:
            indx, section.go_to = (self.SECTION_KEYS.index(section.go_to), None)
            self._go_to_section(indx)
        self._render()
        if self.quit_prompt is not None:
            self.quit_prompt.draw()

    def _handle_quit_prompt_key(self, keypress):
        answer = self.quit_prompt.handle_keypress(keypress)
        if answer == "quit":
            self.running = False
        elif answer == "cancel":
            self.quit_prompt = None
            for win in (self.stdscr, self.book_win):    # what was below it
                win.touchwin()
                win.noutrefresh()

    def _render(self):
        drew = False

        if self.chrome_dirty:
            self.book_win.erase()
            if self.current_section.is_cover:
                draw_cover(self.book_win)
            else:
                draw_book(self.book_win)
                draw_tabs(self.tabs_win, self.current_section_indx, self.SECTION_KEYS)
            self.outside = draw_around_book(self.book_win)
            self.chrome_dirty = False
            self.current_section.dirty = True
            drew = True

        if self.current_section.dirty:
            self.current_section.draw(self.pages_win)
            drew = True

        if self.page_turn is not None:
            if self.page_turn.draw(self.book_win, self.outside, changed=drew):
                return
            self.page_turn = None
            self.book_win.touchwin()    # the turning page was on top of it
            drew = True

        if drew:
            self.book_win.noutrefresh()
            self.tabs_win.noutrefresh()
            self.pages_win.left.noutrefresh()
            self.pages_win.right.noutrefresh()
            

        



        

