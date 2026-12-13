import curses
from rendering.helpers import draw_2d, safe_addstr
from rendering.component_drawings import Drawing, get_drawing
from database import Database
from graphics.palette import Color
from .helpers import format_entries, format_entry, edit_text, parse_value, \
                     BOOL_COLS, LARGE_WORDS, SECTION_NAMES, Pages
from .draft import Draft
from recognition import Match, complete_number, implied, part_names, recognize, section_of, standard_values
from dataclasses import replace
import logging
import textwrap




class Section:
    BACKSPACE_KEYS = (curses.KEY_BACKSPACE, 127, 8)
    ENTER_KEYS = (10, 13, curses.KEY_ENTER)
    is_cover = False            # True = the book is closed
    go_to: str | None = None    # set it to the key of a section to open that one
    ART_VERTICAL_BIAS = 0.4     # 0 = right below the title, 1 = right above the datasheet

    # datasheet margins (also used by subclasses to place their art above it)
    DATASHEET_SIDES_BORDER = 8
    DATASHEET_LOWER_BORDER = 6
    DATASHEET_MIN_WIDTH = 12    # narrower than this: datasheet not drawn
    DATASHEET_MIN_FILLER = 3
    BUTTONS_GAP = 1             # rows between datasheet and buttons (the last one is for messages)

    def __init__(self, key: str, database: Database, pages: Pages):
        self.key = key
        self.database = database
        self.dirty = True
        self.large_word = LARGE_WORDS[key]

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
        self._datasheet_bottom = 0  # first free row below the datasheet

        # for the buttons on the left page
        self.on_left_page = False
        self.action = None      # None, or the pressed button: "add", "delete", "edit"
        self.button = 0         # highlighted one, index in _buttons()
        self.draft: Draft | None = None     # what is being typed, only while adding/editing
        # where the code printed on the component goes. "code" is not in the database: it's a field
        # that exists only while adding, to fill in the other ones
        columns = database.column_types(key) if key in SECTION_NAMES else {}
        self.code_field = next((name for name in ("part", "name") if name in columns), "code")
        self.error = ""
        self._target_id = None  # id of the component to delete/edit
        self._id_to_select = None   # makes update() select this component in the table
        self._utf8 = b""        # incomplete non-ASCII character (they arrive one byte at a time)

    def do_checks(self):
        if not self.columns: return
        try:
            local_column_names = {col[0] for col in self.columns}
            db_column_names = set(self.database.columns(self.key))
            if local_column_names != db_column_names:
                raise Exception(f"column names do not correspond to database values for section {self.key}")
        except KeyError: pass

    @property
    def captures_keys(self):
        """True when letters are not shortcuts (e.g. [a]/[d] to change section)."""
        return self.typing or self.on_left_page

    @property
    def uses_esc(self):
        """True when [esc] goes one step back here, otherwise it's to quit."""
        return self.captures_keys

# ___ KEYPRESSES __________________________________________
    def handle_keypress(self, keypress):
        if keypress == -1:
            return
        if self.typing:
            self._handle_typing_key(keypress)
        elif self.on_left_page:
            self._handle_left_page_key(keypress)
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
            if self.selected_entry == -1 and self.all_entries:
                self.enter = True       # on the header: sort
            elif self.columns:          # on a component (or nothing to select: can still add)
                self.on_left_page = True
                self.button = 0
        elif key == 9: # Tab
            self._move_datasheet_selection(1)
        elif key == curses.KEY_BTAB: # Shift+Tab
            self._move_datasheet_selection(-1)

    def _handle_left_page_key(self, key):
        self.error = ""
        if key == 27: # esc: one step back
            if self.action: self._end_action()
            else: self.on_left_page = False
        elif self.draft is not None and self.draft.field is not None:
            self._handle_field_key(key)
        elif self.draft is not None and self.draft.on_drawing:
            self._handle_art_key(key)
        else:
            self._handle_button_key(key)

    def _handle_button_key(self, key):
        buttons = self._buttons()
        if key == curses.KEY_LEFT:
            self.button = max(0, self.button - 1)
        elif key == curses.KEY_RIGHT:
            self.button = min(len(buttons) - 1, self.button + 1)
        elif key in self.ENTER_KEYS:
            self._press_button(buttons[self.button])
        elif self.draft is not None:
            self._handle_draft_movement(key)

    def _handle_field_key(self, key):
        if key == curses.KEY_LEFT:
            self._change_field(-1)
        elif key == curses.KEY_RIGHT:
            self._change_field(1)
        elif key in self.ENTER_KEYS:
            self._handle_draft_movement(curses.KEY_DOWN)
        elif key in self.BACKSPACE_KEYS:
            self.draft.backspace()
        elif 32 <= key <= 126:
            self.draft.type(chr(key))
        elif 128 <= key <= 255:
            char = self._utf8_char(key)
            if char: self.draft.type(char)
        else:
            self._handle_draft_movement(key)

    def _change_field(self, step):
        """Left/right on a field: -1/+1 for the quantity, previous/next suggestion for the others.
        The first suggestion is the one that completes what is being typed."""
        if self.draft.field != "qty":
            self.draft.cycle(step)
            return
        try:
            qty = parse_value("qty", "INTEGER", self.draft.texts["qty"])
        except ValueError:
            return      # not a number: nothing to add to
        self.draft.set_typed(str(max(0, qty + step)))

    def _handle_draft_movement(self, key):
        if key in (curses.KEY_DOWN, 9):
            self.draft.move(1)
        elif key in (curses.KEY_UP, curses.KEY_BTAB):
            self.draft.move(-1)
        self.button = 0

    def _utf8_char(self, byte) -> str:
        """The character that this byte completes, "" if the rest is still to come."""
        self._utf8 += bytes([byte])
        char = ""
        try:
            char = self._utf8.decode("utf-8")
        except UnicodeDecodeError:
            if len(self._utf8) < 4: return ""
        self._utf8 = b""
        return char

# ___ ACTIONS (add, delete, edit) _________________________
    def _buttons(self):
        if self.action: return ["confirm", "cancel"]
        if not self.all_entries: return ["add"]
        return ["add", "delete", "edit"]

    def _press_button(self, name):
        if name == "confirm":
            if self.action == "delete": self._confirm_delete()
            else: self._confirm_draft()
        elif name == "cancel":
            self._end_action()
        else:
            self._start_action(name)

    def _start_action(self, name):
        self._target_id = None if name == "add" else self._datasheet_entry()["id"]
        self.action = name
        if name == "delete":
            self.button = self._buttons().index("cancel")   # so a double [enter] deletes nothing
            return

        fields = [col for col in self.database.columns(self.key) if col != "id"]
        if name == "add":
            fields = [self.code_field, *(col for col in fields if col != self.code_field)]
            texts = {col: "" for col in fields}
        else:
            entry = self.database.get_entry(self.key, self._target_id)
            texts = {col: edit_text(col, entry[col]) for col in fields}
        self.draft = Draft(texts, self._autofill, self._suggestions, self._tidy, self._art_editable)
        self.button = 0

    def _end_action(self):
        """Back to the add/delete/edit buttons."""
        action, self.action = self.action, None
        self.draft = None
        self._utf8 = b""
        buttons = self._buttons()
        self.button = buttons.index(action) if action in buttons else 0

    def _confirm_delete(self):
        self.database.delete_entry(self.key, self._target_id)
        self._end_action()
        self.on_left_page = False

    def _confirm_draft(self):
        types = self.database.column_types(self.key)
        names = [name for name in self.draft.names if name in types]
        if not any(self.draft.texts[name].strip() for name in names):
            self.error = "fill in at least one field"
            return

        # when editing only the changed fields are written: the others keep their exact value
        values = {}
        for name in (names if self.action == "add" else self.draft.changed()):
            try:
                values[name] = parse_value(name, types[name], self.draft.texts[name])
            except ValueError as e:
                self.error = f"{name}: {e}"
                self.draft.go_to(name)
                return

        if self.action == "add":
            self._id_to_select = self.database.add_entry(self.key, values)
            self.searchbar_buffer = ""      # otherwise the search could hide the new component
        else:
            self.database.update_entry(self.key, self._target_id, values)
            self._id_to_select = self._target_id
        self._end_action()
        self.on_left_page = False

# ___ AUTOCOMPLETE (while adding/editing) _________________
    def _recognize(self, code) -> tuple[Match | None, list[dict]]:
        """(what is known about a code, the components of the catalogue that have it).
        What you wrote in the catalogue counts more than the built-in data."""
        if not code.strip():
            return None, []
        match = recognize(self.key, code)
        if self.code_field == "code":
            return match, []
        names = {code.strip(), match.name if match and match.name else code.strip()}
        owned = self.database.entries_named(self.key, self.code_field, names, except_id=self._target_id)
        if owned:
            values = {name: edit_text(name, value) for name, value in owned[0].items()
                      if name not in ("id", "qty", "notes", self.code_field) and value not in (None, "")}
            if match is None:
                match = Match(owned[0][self.code_field])
            from_marking = match.name == match.known_as     # then the package is surely the SMD one
            match = replace(match, values={**values, **match.values} if from_marking
                            else {**match.values, **values}, guessed=False)
        return match, owned

    def _autofill(self, texts) -> dict[str, str]:
        """What the other fields should be, given the typed ones."""
        match, _ = self._recognize(texts.get(self.code_field, ""))
        found = dict(match.values) if match else {}
        typed = {name: text for name, text in texts.items() if text}
        return {**implied(self.key, {**found, **typed}), **found}

    def _suggestions(self, name, typed) -> list[str]:
        """What left/right offer for a field, best first; [] = text input only.
        Draft keeps only the ones that match what is being typed."""
        if name in ("qty", "notes"): return []
        if name in BOOL_COLS: return ["v", "x"]
        if name == "code": return part_names(self.key)
        used = [edit_text(name, value) for value in self.database.common_values(self.key, name)]
        if name == self.code_field: return used + part_names(self.key)
        return complete_number(name, typed) + used + standard_values(self.key, name)

    def _tidy(self, name, text) -> str:
        """Called when the cursor leaves a field: 'bc547' -> 'BC547', '1AM' -> 'MMBT3904'."""
        if name != self.code_field: return text
        match, _ = self._recognize(text)
        if match is None or match.name is None: return text
        same = match.name.upper() == text.strip().upper()
        return text.strip() if same and not text.islower() else match.name

    def _completion(self) -> str:
        """The rest of the first suggestion, shown after the cursor. Not for numbers: 47 could be
        both 47 nF and 47 µF."""
        types = self.database.column_types(self.key)
        if types.get(self.draft.field, "TEXT").startswith("TEXT"):
            return self.draft.completion
        return ""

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
        self.draw_buttons(pages.left)

        self.draw_searchbar(pages.right)
        self.draw_table(pages.right)
        self.dirty = False

    def draw_title(self, win):
        lage_section_name_lines = self.large_word["text"].splitlines()
        # large_word_h, large_word_w = (len(lage_section_name_lines), len(lage_section_name_lines[0]))
        large_word_y, large_word_x = (1, 1)
        draw_2d(win, large_word_y, large_word_x, lage_section_name_lines)

    def draw_art(self, win):
        self._art_bottom = 0
        entry, drawing = self._drawing()
        if not drawing.lines:
            return
        page_h, page_w = win.getmaxyx()
        y = self._art_y(win, drawing.h)
        x = max(0, (page_w - drawing.w) // 2)
        drawing.draw(win, y, x, **self.drawing_details(entry))
        self._art_bottom = y + drawing.h

    def _art_y(self, win, art_h):
        """Top row of the art: below the title on small pages, further down on large ones."""
        page_h, page_w = win.getmaxyx()
        title_h = len(self.large_word["text"].splitlines())
        min_y = 1 + title_h + 1

        entry = self._datasheet_entry()
        datasheet_h = 0
        datasheet_w = page_w - 2 * self.DATASHEET_SIDES_BORDER
        if entry is not None and datasheet_w >= self.DATASHEET_MIN_WIDTH:
            datasheet_h = len(self._layout_datasheet(entry, datasheet_w)) + self.DATASHEET_LOWER_BORDER

        max_y = page_h - datasheet_h - art_h - 1
        free = max(0, max_y - min_y)
        return min_y + int(free * self.ART_VERTICAL_BIAS)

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
            if i == self.selected_entry and self.action != "add":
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
        self._datasheet_bottom = 0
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
        if self.draft is not None:
            sel = list(entry).index(self.draft.field) if self.draft.field else None
        autofilled = self.draft.autofilled if self.draft is not None else ()

        lines = self._layout_datasheet(entry, width)

        # anchored to the bottom of the page; grows upwards
        y = page_h - self.DATASHEET_LOWER_BORDER - len(lines)
        # short page: slide down into the bottom margin rather than cover the art
        y = min(max(y, self._art_bottom), page_h - 1 - len(lines))
        x = self.DATASHEET_SIDES_BORDER
        self._datasheet_bottom = y + len(lines)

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
                    value_color = Color.BASE if key in autofilled else text_color
                    safe_addstr(win, y, x + len(key) + len(filler), chunk, value_color)
                    if self.draft is not None and key == self.draft.field:
                        self._draw_input(win, y, x + len(key) + len(filler), chunk)
                    if self.draft is not None and key == self.code_field:
                        mark, color = self._code_mark()
                        safe_addstr(win, y, x + width + 4, mark, color)     # after the arrows
                else:    # continuation line: just the value, still right-aligned
                    safe_addstr(win, y, x + width - len(chunk), chunk, text_color)
            y += 1

    def _draw_input(self, win, y, x, chunk):
        """Colors the text input inside an already drawn chunk (see _input_chunk) and, if
        left/right change it, adds the arrows after it, in the margin: 'text  <>'."""
        completion = self._completion()
        n_after = len(completion) if completion and chunk.endswith(completion) else 1
        text, after = chunk[:-n_after], chunk[-n_after:]
        safe_addstr(win, y, x, text, Color.SEARCH_TEXT)
        safe_addstr(win, y, x + len(text), after, Color.DARK)
        safe_addstr(win, y, x + len(text), after[0], Color.HEADER_SELECTED)   # cursor
        if self.draft.has_suggestions or self.draft.field == "qty":
            safe_addstr(win, y, x + len(chunk) + 1, "<>", Color.BASE)

    def draw_buttons(self, win):
        """Right below the datasheet: boxes with a message above or, if there is no space for
        them (short page), a single row with the message on the right."""
        if not self.columns:
            self._draw_hints(win)
            return
        GAP = 3
        page_h, page_w = win.getmaxyx()
        # no datasheet (e.g. empty section): where it would have ended
        datasheet_bottom = self._datasheet_bottom or page_h - self.DATASHEET_LOWER_BORDER
        y = datasheet_bottom + self.BUTTONS_GAP
        boxed = y + 3 <= page_h - 1     # the last row is for the hints
        # very short page: the datasheet leaves one row only, shared by buttons and hints
        shared_row = datasheet_bottom > page_h - 2
        if not boxed:
            y = page_h - 1 if shared_row else min(y, page_h - 2)
        buttons = self._buttons()
        on_buttons = self.on_left_page and (self.draft is None or self.draft.on_buttons)

        x = max(0, (page_w - sum(len(name) + 4 for name in buttons) - GAP * (len(buttons) - 1)) // 2) \
            if boxed else 1
        for i, name in enumerate(buttons):
            border_color = Color.BASE if self.on_left_page else Color.DARK
            text_color = Color.HEADER_SELECTED if on_buttons and i == self.button else border_color
            line = "─" * (len(name) + 2)
            if boxed:
                safe_addstr(win, y, x, f".{line}.", border_color)
                safe_addstr(win, y + 1, x, f"│{' ' * len(line)}│", border_color)
                safe_addstr(win, y + 2, x, f"`{line}'", border_color)
                safe_addstr(win, y + 1, x + 1, f" {name} ", text_color)
            else:
                safe_addstr(win, y, x, f"[{' ' * len(line)}]", border_color)
                safe_addstr(win, y, x + 1, f" {name} ", text_color)
            x += len(name) + 4 + (GAP if boxed else 1)

        text, color = self._buttons_message()
        if boxed:
            text = self._fit(text, page_w - 2).strip()
            safe_addstr(win, y - 1, (page_w - len(text)) // 2, text, color)
        else:
            safe_addstr(win, y, x + 1, self._fit(text, max(0, page_w - x - 1)), color)

        if not shared_row:
            self._draw_hints(win)
        elif not text:
            self._draw_hints(win, x + 1)

    def _buttons_message(self):
        if self.error:
            return self.error, Color.RED
        if self.action == "delete":
            return f"delete component {self._target_id}?", Color.BASE
        if self.draft is not None:
            return self._draft_message()
        return "", Color.BASE

    def _draft_message(self):
        """What is known about the code or, on the other fields, the suggestions."""
        code = self.draft.texts.get(self.code_field, "").strip()
        match, owned = self._recognize(code)
        if self.draft.field == self.code_field and (code or not self.draft.has_suggestions):
            if not code: return "type the code printed on the component", Color.SEARCH_HINT
            if match is not None: return self._match_message(match, owned)
            other = section_of(code, other_than=self.key)
            if other: return f"! {code.upper()} goes in {SECTION_NAMES[other]}", Color.ORANGE
            if self.draft.completes:
                return "x " + "  ".join(self.draft.suggestions[:20]), Color.SEARCH_HINT
            return "x not recognized", Color.ORANGE
        if self.draft.on_buttons and code and match is None and self.code_field == "code":
            return f"{code} is not recognized: it won't be saved", Color.ORANGE
        if self.draft.field not in (None, "qty") and self.draft.has_suggestions:
            return "  ".join(self.draft.suggestions[:20]), Color.SEARCH_HINT
        return "", Color.BASE

    @staticmethod
    def _match_message(match: Match, owned: list[dict]):
        text, color = "v recognized", Color.GREEN
        if match.known_as and match.known_as != match.name: text += f" as {match.known_as}"
        elif match.name: text += f": {match.name}"
        if match.guessed: text, color = "~ guessed from the name, check it", Color.YELLOW
        if match.unknown_words: text, color = f"~ ignored: {' '.join(match.unknown_words)}", Color.YELLOW
        if owned: text += f" - you already have {sum(entry['qty'] for entry in owned)}"
        return text, color

    def _code_mark(self):
        code = self.draft.texts[self.code_field].strip()
        match, _ = self._recognize(code)
        if not code: return "", Color.BASE
        if match is None: return "x", Color.ORANGE
        return ("~", Color.YELLOW) if match.guessed or match.unknown_words else ("v", Color.GREEN)

    def _draw_hints(self, win, x=0):
        """The available keys, centered on the last row of the page (from column x on).
        Always one line: the hints that don't fit are left out."""
        SEPARATOR = "   "
        page_h, page_w = win.getmaxyx()
        available_w = page_w - x
        text = ""
        for key, description in self._hints():
            hint = f"[{key}] {description}"
            longer = text + SEPARATOR + hint if text else hint
            if len(longer) <= available_w:
                text = longer
        safe_addstr(win, page_h - 1, x + (available_w - len(text)) // 2, text, Color.SEARCH_HINT)

    def _hints(self) -> list[tuple[str, str]]:
        """(key, what it does) for the keys that work right now, most important first.
        The obvious ones (e.g. arrows to scroll the table) are not listed."""
        if self.typing:
            return [("enter", "keep results"), ("esc", "clear search")]

        if self.on_left_page:
            if self.draft is None:
                return [("esc", "cancel" if self.action else "back to table")]
            if self.draft.on_drawing:
                return self._art_hints()
            if self.draft.on_buttons:
                if self._art_editable():
                    return [("↑", "back to fields"), ("↓", "drawing"), ("esc", "cancel")]
                return [("↑↓", "back to fields"), ("esc", "cancel")]
            hints = [("enter", "next"), ("esc", "cancel")]
            if self.draft.pos == 0 and self._art_editable():   # the drawing is right above
                hints.insert(0, ("↑", "drawing"))
            if self.draft.field == "qty":
                hints.insert(0, ("←→", "-1/+1"))
            elif self._completion():
                hints.insert(0, ("→", "complete"))
            elif self.draft.has_suggestions:
                hints.insert(0, ("←→", "suggestions"))
            return hints

        change_section = ("a/d", "section")
        if not self.columns:
            return [change_section, ("esc", "quit")]
        if not self.all_entries:
            hints = [("enter", "add"), change_section]
        elif self.selected_entry == -1:     # on the header
            hints = [("enter", "sort"), ("←→", "column"), change_section, ("tab", "fields")]
        else:
            hints = [("enter", "actions"), change_section, ("tab", "fields")]
            if self.selected_entry == 0:    # the header is right above
                hints.insert(2, ("↑", "sort"))
        if self.searchbar_buffer:           # otherwise the searchbar itself says it
            hints.insert(1, ("s", "edit search"))
        return hints + [("esc", "quit")]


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
        (so the datasheet doesn't vanish while the cursor is on the header/searchbar).
        While adding/editing: the texts typed so far."""
        if self.draft is not None:
            return {"id": self._target_id or "new", **self.draft.texts}
        n = len(self.all_entries)
        if n == 0:
            return None
        if self.selected_entry != -1:
            self.last_selected_entry = self.selected_entry
        self.last_selected_entry = max(0, min(self.last_selected_entry, n - 1))
        return self.all_entries[self.last_selected_entry]

    def _art_entry(self):
        """The entry to draw. While adding/editing the typed texts are normalized like in the
        table ('4k7' -> '4.7 kΩ') and the ones that aren't valid (yet) are left empty."""
        if self.draft is None:
            return self._datasheet_entry()
        types = self.database.column_types(self.key)
        values = {}
        for name, text in self.draft.texts.items():
            if name not in types: continue
            try:
                values[name] = parse_value(name, types[name], text)
            except ValueError:
                values[name] = None
        return format_entry(values)

    def _drawing(self) -> tuple[dict, Drawing]:
        """(the entry to draw, its drawing)"""
        entry = self._art_entry() or {}
        return entry, get_drawing(self.drawing_name(entry))

    def _layout_datasheet(self, entry, width):
        """Returns a list of visual lines: (field_index, key, value_chunk).
        key is "" on continuation lines of a wrapped value."""
        lines = []
        for idx, (key, value) in enumerate(entry.items()):
            key = str(key)
            text = str(value).strip() or "—"
            value_w = max(8, width - len(key) - 2 - self.DATASHEET_MIN_FILLER)
            if self.draft is not None and key == self.draft.field:
                chunks = [self._input_chunk(value, value_w)]
            else:
                chunks = textwrap.wrap(text, value_w) or ["—"]
            for n, chunk in enumerate(chunks):
                lines.append((idx, key if n == 0 else "", chunk))
        return lines

    def _input_chunk(self, text, width):
        """The text being typed and a cell for the cursor or, if there is space, what would complete
        it (the cursor is on its first letter). Always one line: of a long text only the end is visible."""
        completion = self._completion()
        if completion and len(text) + len(completion) <= width:
            return text + completion
        text_w = max(1, width - 1)
        if len(text) > text_w:
            text = "…" + text[len(text) - text_w + 1:]
        return f"{text} "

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

        # a component was just added/edited: keep it selected wherever the sorting puts it
        if self._id_to_select is not None:
            ids = [entry["id"] for entry in self.all_entries]
            if self._id_to_select in ids:
                self.selected_entry = ids.index(self._id_to_select)
                self.selected_col = ""
            self._id_to_select = None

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
    def on_leave(self): ...     # another section is about to be opened

    # the drawing (entry: the component, formatted as in the table; {} if there is none)
    def drawing_name(self, entry) -> str | None:
        """Which drawing of components_art.toml to use for a component, None for no drawing."""
        return self.key
    def drawing_details(self, entry) -> dict:
        """What else the drawing needs to know, see rendering/component_drawings.py."""
        return {}
    def _art_editable(self) -> bool:
        """True: while adding/editing the cursor can also go on the drawing."""
        return False
    def _handle_art_key(self, key): ...     # only if _art_editable()
    def _art_hints(self): return []
    def draw_left_extras(self, win): ...
