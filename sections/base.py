import curses
from rendering.helpers import draw_2d, safe_addstr
from database import Database
from graphics.palette import Color
from .helpers import format_entries, LARGE_WORDS, COMPONENTS_ART, Pages
import logging
import textwrap




class Section:
    BACKSPACE_KEYS = (curses.KEY_BACKSPACE, 127, 8)
    ENTER_KEYS = (10, 13, curses.KEY_ENTER)

    # datasheet margins (also used by subclasses to place their art above it)
    DATASHEET_SIDES_BORDER = 8
    DATASHEET_LOWER_BORDER = 6
    DATASHEET_MIN_WIDTH = 12    # narrower than this: datasheet not drawn

    def __init__(self, key: str, database: Database, pages: Pages):
        self.key = key
        self.database = database
        self.dirty = True
        self.large_word = LARGE_WORDS[key]
        self.component_art = COMPONENTS_ART[key]

        # self.rows = []      # list of tuples/dicts from the database
        self.columns = []   # (header, min width, priority (1 is highest)) - order is as visualized
        self.selected_entry = 0
        self.last_selected_entry = 1
        self.selected_col = ""
        self._last_col = ""
        self.scroll = 0

        # input for update()
        self.scroll_command = 0     # +1/-1 scroll down/up, 0 do nothing
        self.select_col_command = 0 # +1/-1 next/previous, 0 do nothing
        self.enter = False
        self.typing = False
        

        # output of update()
        self.header_distrib = []
        self.all_entries = []
        self.sorting_col = "id"
        self.reversed_sort = False
        self.SEARCHBAR_TEXT_BASE = "press [s] to search for a component..."
        self.searchbar_buffer = ""

        # for datasheet
        self.last_selected_entry = 0
        self.datasheet_selected = None # None = no line selected, otherwise index of the field
        self._datasheet_n_fields = 0
        self._art_bottom = 0    # first free row below the art (set by draw_art)
        

    def do_checks(self):
        if not self.columns: return
        try:
            local_column_names = {col[0] for col in self.columns}
            db_column_names = set(self.database.columns(self.key))
            if local_column_names != db_column_names:
                raise Exception(f"column names do not correspond to database values for section {self.key}")
        except KeyError: pass

# ___ KEYPRESSES __________________________________________
    def handle_keypress(self, keypress):
        if keypress == -1:
            return
        if self.typing:
            self._handle_typing_key(keypress)
        else:
            self._handle_navigation_key(keypress)
        self.dirty = True

    def _handle_typing_key(self, key):
        if key in self.BACKSPACE_KEYS:
            self.searchbar_buffer = self.searchbar_buffer[:-1]
        elif key == 27: # esc
            self.typing = False
            self.searchbar_buffer = ""
            self.selected_entry = 0
        elif key in self.ENTER_KEYS:
            self.typing = False
            self.selected_entry = 0
        elif 32 <= key <= 126:
            self.searchbar_buffer += chr(key)

    def _handle_navigation_key(self, key):
        if key == ord('s'):
            self.typing = True
            self._last_col = self.selected_col or self._last_col
            self.selected_col = ""
            self.selected_entry = -1
        elif key == curses.KEY_UP:
            self.scroll_command = -1
        elif key == curses.KEY_DOWN:
            self.scroll_command = 1
        elif key == curses.KEY_LEFT:
            self.select_col_command = -1
        elif key == curses.KEY_RIGHT:
            self.select_col_command = 1
        elif key in self.ENTER_KEYS:
            self.enter = True
        elif key == 9: # Tab
            self._move_datasheet_selection(1)
        elif key == curses.KEY_BTAB: # Shift+Tab
            self._move_datasheet_selection(-1)

# ___ SIZING FOR DRAWS ____________________________________
    def _generate_table_sizing(self, page):
        UPPER_BORDER, LOWER_BORDER, SIDES_BORDER = (5, 1, 3)
        page_h, page_w = page.getmaxyx()
        self.table_h, self.table_w = (page_h - (UPPER_BORDER + LOWER_BORDER), page_w - 2*SIDES_BORDER)
        self.table_y, self.table_x = (UPPER_BORDER, SIDES_BORDER)

    def _generate_searchbar_sizing(self, page):
        UPPER_BORDER, SIDES_BORDER, HEIGHT = (1, 1, 3)
        page_h, page_w = page.getmaxyx()
        self.searchbar_h, self.searchbar_w = (HEIGHT, page_w - 2*SIDES_BORDER)
        self.searchbar_y, self.searchbar_x = (UPPER_BORDER, SIDES_BORDER)

# ___ DRAWING _____________________________________________
    def draw(self, pages: Pages):
        self._generate_table_sizing(pages.right)
        self._generate_searchbar_sizing(pages.right)
        self.update()
        pages.left.erase()
        pages.right.erase()

        self.draw_title(pages.left)
        self.draw_art(pages.left)
        self.draw_datasheet(pages.left)
        self.draw_left_extras(pages.left)
        self.draw_datasheet(pages.left)

        self.draw_searchbar(pages.right)
        self.draw_table(pages.right)
        self.dirty = False

    def draw_title(self, win):
        lage_section_name_lines = self.large_word["text"].splitlines()
        # large_word_h, large_word_w = (len(lage_section_name_lines), len(lage_section_name_lines[0]))
        large_word_y, large_word_x = (1, 1)
        draw_2d(win, large_word_y, large_word_x, lage_section_name_lines)

    def draw_table(self, win):
        n_entries = len(self.all_entries)
        capacity = max(0, self.table_h - 2)

        if self.selected_entry != -1:
            self.selected_entry = max(0, min(self.selected_entry, n_entries - 1)) if n_entries else 0
            if self.selected_entry < self.scroll:
                self.scroll = self.selected_entry
            elif self.selected_entry >= self.scroll + capacity:
                self.scroll = self.selected_entry - capacity + 1
            self.scroll = max(0, min(self.scroll, max(0, n_entries - capacity)))

        x = self.table_x
        for i, (name, width) in enumerate(self.header_distrib): 
            if self.selected_col == name: color = Color.HEADER_SELECTED
            else: color = Color.HEADER

            text = name
            if self.sorting_col == name:
                if self.reversed_sort: text += " ▼"
                else: text += " ▲"
            safe_addstr(win, self.table_y, x, text.ljust(width), color)
            x += width + 1
        safe_addstr(win, self.table_y + 1, self.table_x, "─" * self.table_w)

        color = Color.ROW_EVEN if self.scroll % 2 == 0 else Color.ROW_ODD
        for i in range(self.scroll, min(self.scroll + capacity, n_entries)):
            color = Color.ROW_EVEN if i % 2 == 0 else Color.ROW_ODD
            if i == self.selected_entry:
                color = Color.ROW_SELECTED
            string = ""
            for name, width in self.header_distrib:
                string += self._fit(self.all_entries[i][name], width) + " "
            safe_addstr(win, self.table_y + 2 + (i - self.scroll), self.table_x, string, color)

    def draw_searchbar(self, win):
        text_w = self.searchbar_w - 11
        text = self.SEARCHBAR_TEXT_BASE
        color = Color.SEARCH_HINT
        if self.typing or self.searchbar_buffer:
            text = self.searchbar_buffer
            color = Color.SEARCH_TEXT
        text = self._fit(text, text_w)
        safe_addstr(win, self.searchbar_y, self.searchbar_x, f"  _   .{'─' * (text_w + 2)}.")
        safe_addstr(win, self.searchbar_y + 1, self.searchbar_x, f" (@)  │{' ' * (text_w + 2)}│")
        safe_addstr(win, self.searchbar_y + 2, self.searchbar_x, f" /    `{'─' * (text_w + 2)}'")
        safe_addstr(win, self.searchbar_y + 1, self.searchbar_x + 8, text, color)

    def draw_datasheet(self, win):
        DATASHEET_FILLER = '_'
        page_h, page_w = win.getmaxyx()
        width = page_w - 2 * self.DATASHEET_SIDES_BORDER
        if width < self.DATASHEET_MIN_WIDTH:
            return

        entry = self._datasheet_entry()
        if entry is None:
            self._datasheet_n_fields = 0
            return

        self._datasheet_n_fields = len(entry)
        if self.datasheet_selected is not None:
            self.datasheet_selected = min(self.datasheet_selected, len(entry) - 1)
        sel = self.datasheet_selected

        lines = self._layout_datasheet(entry, width)

        # anchored to the bottom of the page; grows upwards
        y = page_h - self.DATASHEET_LOWER_BORDER - len(lines)
        # short page: slide down into the bottom margin rather than cover the art
        y = min(max(y, self._art_bottom), page_h - 1 - len(lines))
        x = self.DATASHEET_SIDES_BORDER

        for idx, key, chunk in lines:
            if y >= 1:  # don't draw over the title row
                if sel is None:
                    text_color, filler_color = Color.BASE, Color.DARK
                else:
                    text_color = filler_color = Color.BASE if idx == sel else Color.DARK

                if key:  # first line of a field: key ____ value
                    filler_w = max(0, width - len(key) - len(chunk) - 2)
                    filler = " " + DATASHEET_FILLER * filler_w + " "
                    safe_addstr(win, y, x, key, text_color)
                    safe_addstr(win, y, x + len(key), filler, filler_color)
                    safe_addstr(win, y, x + len(key) + len(filler), chunk, text_color)
                else:    # continuation line: just the value, still right-aligned
                    safe_addstr(win, y, x + width - len(chunk), chunk, text_color)
            y += 1



# ___ LOGIC / HELPERS _____________________________________
    def _get_column_distribution(self, table_width):
        order_of_importance = sorted(self.columns, key=lambda x: x[2])

        available_w = table_width + 1
        visualized_columns: list[str] = [] 
        largest_size = 0
        for column in order_of_importance:
            cost = column[1] + 1
            if available_w - cost < 0: break
            available_w -= cost
            visualized_columns.append(column[0])
            if column[1] > largest_size: largest_size = column[1]

        try:
            to_distribute_each = available_w // len(visualized_columns)
        except ZeroDivisionError: to_distribute_each = 0
        extra = available_w - (to_distribute_each * len(visualized_columns))
        extra_already_assigned = False

        final_ditrib: list[tuple[str, int]] = [] # (name, width)
        for column in self.columns:
            if column[0] not in visualized_columns:
                continue

            if column[1] == largest_size and not extra_already_assigned:
                extra_already_assigned = True
                final_ditrib.append((column[0], column[1] + to_distribute_each + extra))
            else:
                final_ditrib.append((column[0], column[1] + to_distribute_each))

        return final_ditrib

    def _fit(self, text, width, ellipsis="..."):
        text = str(text)
        if len(text) <= width:
            return text.ljust(width)
        if width <= len(ellipsis):
            return text[:width]
        return text[:width - len(ellipsis)] + ellipsis

    def _datasheet_entry(self):
        """The entry to show: the one selected in the table, or the last one that was
        (so the datasheet doesn't vanish while the cursor is on the header/searchbar)."""
        n = len(self.all_entries)
        if n == 0:
            return None
        if self.selected_entry != -1:
            self.last_selected_entry = self.selected_entry
        self.last_selected_entry = max(0, min(self.last_selected_entry, n - 1))
        return self.all_entries[self.last_selected_entry]

    def _layout_datasheet(self, entry, width):
        """Returns a list of visual lines: (field_index, key, value_chunk).
        key is "" on continuation lines of a wrapped value."""
        DATASHEET_MIN_FILLER = 3
        lines = []
        for idx, (key, value) in enumerate(entry.items()):
            key = str(key)
            text = str(value).strip() or "—"
            value_w = max(8, width - len(key) - 2 - DATASHEET_MIN_FILLER)
            chunks = textwrap.wrap(text, value_w) or ["—"]
            for n, chunk in enumerate(chunks):
                lines.append((idx, key if n == 0 else "", chunk))
        return lines

    def _move_datasheet_selection(self, step):
        """Cycles: no selection -> field 0 -> field 1 -> ... -> no selection."""
        n = self._datasheet_n_fields
        if n == 0:
            return
        pos = 0 if self.datasheet_selected is None else self.datasheet_selected + 1
        pos = (pos + step) % (n + 1)
        self.datasheet_selected = None if pos == 0 else pos - 1

    def update(self):
        self.header_distrib = self._get_column_distribution(self.table_w)

        # sorting
        if self.enter and self.selected_col != "":
            self.sorting_col = self.selected_col
            self.reversed_sort = not self.reversed_sort
        self.enter = False


        search = self.searchbar_buffer or None
        self.all_entries = format_entries(
            self.database.get_entries(self.key, search, self.sorting_col, self.reversed_sort)
        )
        n = len(self.all_entries)
        col_names = [name for name, _ in self.header_distrib]

        # header mode (not while typing)
        if self.selected_entry == -1 and not self.typing and self.selected_col not in col_names:
            if self._last_col in col_names:
                self.selected_col = self._last_col
            else:
                self.selected_col = col_names[0] if col_names else ""

        # vertical movement
        if self.scroll_command == 1:
            if self.selected_entry == -1:
                if n > 0:
                    self._last_col = self.selected_col
                    self.selected_col = ""
                    self.selected_entry = 0
            else:
                if self.selected_entry == n - 1:
                    self.selected_entry = 0
                else:
                    self.selected_entry += 1
        elif self.scroll_command == -1:
            if self.selected_entry > 0:
                self.selected_entry -= 1
            elif self.selected_entry == 0:
                self.selected_entry = -1
                self.selected_col = self._last_col if self._last_col in col_names \
                    else (col_names[0] if col_names else "")
            elif self.selected_entry == -1:
                self.selected_entry = n
                self.selected_col = ""
        self.scroll_command = 0

        if self.selected_entry >= n:
            self.selected_entry = n - 1
            if self.selected_entry == -1:
                self.selected_col = col_names[0] if col_names else ""

        # horizontal movement
        if self.select_col_command != 0 and self.selected_entry == -1 and col_names:
            i = col_names.index(self.selected_col) if self.selected_col in col_names else 0
            i = max(0, min(i + self.select_col_command, len(col_names) - 1))
            self.selected_col = col_names[i]
        self.select_col_command = 0


    
    def handle_section_keypress(self, keypress): return False
    def draw_art(self, win): ...
    def draw_left_extras(self, win): ...


    # def _draw_component_art(self):
    #     if not self.component_art_lines: return
    #     component_artable_h, component_artable_w = (len(self.component_art_lines), len(self.component_art_lines[0]))
    #     component_artable_y, component_artable_x = (13, (self.win_w - component_artable_w)//2 ) # todo: decide spacing
    #     draw_2d(self.l_win, component_artable_y, component_artable_x, self.component_art_lines)
