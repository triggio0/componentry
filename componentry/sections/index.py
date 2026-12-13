import curses
from datetime import date
from .. import transfer
from ..graphics.palette import Color
from ..rendering.component_drawings import get_drawing
from ..rendering.helpers import safe_addstr
from .base import Section
from .helpers import SECTION_NAMES
from .menu import Menu, Option, TextInput, wrap_lines

CREDITS = ["made by triggio0",
           "repo: github.com/triggio0/electronics-catalogue"]


class Index(Section):
    """Left page: the sections, to jump to them. Right page: import, export and credits."""
    SIDES_BORDER = 5        # smaller on small pages
    CONTENTS_GAP = 2        # empty rows added above the menus, if there is space
    TOOLS_GAP = 4
    ART = "flip_flop"
    ART_MARGIN = 1          # empty rows needed above and below the art
    ART_LOWER = 5           # rows below the center of the empty space, at most

    def __init__(self, key, database, pages):
        super().__init__(key, database, pages)
        self.contents = Menu("Sections", [Option(name, lambda key=key: self._open_section(key))
                                          for key, name in SECTION_NAMES.items()])
        # the last one is on the screen, esc goes back to the one before
        self.tools = [Menu("Import / Export", [
            Option("export as .csv", self._export_csv, "a file per section"),
            Option("export as .db", self._export_db, "the whole catalogue"),
            Option("import .csv", self._choose_csv, "adds or updates"),
            Option("import .db", self._choose_db, "replaces everything")])]
        self.selecting = False      # False = only view: there is no cursor until an arrow is pressed
        self.on_tools = False       # which page the cursor is on
        self.message = ("", Color.BASE)

    @property
    def captures_keys(self):
        return len(self.tools) > 1

    @property
    def uses_esc(self):
        return self.selecting

# ___ KEYPRESSES __________________________________________
    def handle_keypress(self, keypress):
        if keypress == -1:
            return
        self.dirty = True
        menu = self.tools[-1] if self.on_tools else self.contents
        if keypress == 27:      # esc: one step back
            self.message = ("", Color.BASE)
            if len(self.tools) > 1: self.tools.pop()
            else: self.selecting = False
        elif not self.selecting:
            self._start_selecting(keypress)
        elif isinstance(menu, TextInput):
            self._handle_typing_key(keypress)
        elif keypress == curses.KEY_UP:
            menu.move(-1)
        elif keypress == curses.KEY_DOWN:
            menu.move(1)
        elif keypress in (curses.KEY_LEFT, curses.KEY_RIGHT) and len(self.tools) == 1:
            self.on_tools = keypress == curses.KEY_RIGHT
        elif keypress in self.ENTER_KEYS and menu.options:
            self._run(menu.options[menu.selected].action)

    def _start_selecting(self, key):
        if key not in (curses.KEY_UP, curses.KEY_DOWN, curses.KEY_LEFT, curses.KEY_RIGHT):
            return
        self.selecting = True
        self.on_tools = key == curses.KEY_RIGHT
        menu = self.tools[-1] if self.on_tools else self.contents
        menu.selected = len(menu.options) - 1 if key == curses.KEY_UP else 0

    def on_leave(self):
        self.selecting = False
        self.message = ("", Color.BASE)

    def _handle_typing_key(self, key):
        menu = self.tools[-1]
        if key in self.ENTER_KEYS:
            if menu.text.strip():
                self._run(lambda: menu.action(menu.text))
        elif key in self.BACKSPACE_KEYS:
            menu.text = menu.text[:-1]
        elif 32 <= key <= 126:
            menu.text += chr(key)
        elif 128 <= key <= 255:
            menu.text += self._utf8_char(key)

    def _run(self, action):
        """The problems with the files are shown to the user."""
        self.message = ("", Color.BASE)
        try:
            action()
        except transfer.ERRORS as e:
            text = e.strerror if isinstance(e, OSError) and e.strerror else str(e)
            self.message = (text, Color.RED)

    def _open_section(self, key):
        self.go_to = key

# ___ IMPORT, EXPORT ______________________________________
    def _back_to_tools(self, message):
        del self.tools[1:]
        self.message = (message, Color.BASE)

    def _export_csv(self):
        self._back_to_tools(f"saved in {transfer.full_path(transfer.export_csv(self.database))}/")

    def _export_db(self):
        self._back_to_tools(f"saved as {transfer.full_path(transfer.export_db(self.database))}")

    def _choose_csv(self):
        self._choose_file("Import .csv", transfer.csv_sources(), self._open_csv, "a .csv file, or a folder of them")

    def _choose_db(self):
        self._choose_file("Import .db", transfer.db_sources(), self._preview_db, "a .db file")

    def _choose_file(self, title, paths, action, what):
        """paths: the ones offered; any other one can be typed."""
        options = [Option(transfer.short_path(path) + ("/" if path.is_dir() else ""),
                          lambda path=path: action(path), _age(path)) for path in paths]
        ask = TextInput(title, lambda text: action(transfer.typed_path(text)),
                        [(f"Path of {what}. You can also drag it here.", Color.BASE)])
        options.append(Option("other path...", lambda: self.tools.append(ask)))
        self.tools.append(Menu(title, options, [] if paths else [("nothing in exports/ yet", Color.DARK)]))

    def _open_csv(self, path):
        if path.is_file() and transfer.section_of(path) is None:
            self.tools.append(Menu(f"Which section is {path.name}?", [
                Option(name, lambda key=key: self._preview_csv(path, key)) for key, name in SECTION_NAMES.items()]))
        else:
            self._preview_csv(path)

    def _preview_csv(self, path, section=None):
        changes = transfer.read_csv(path, self.database, section)
        lines = []
        for change in changes:
            counts = [f"{len(items)} {what}" for items, what in
                      ((change.new, "new"), (change.changed, "changed"), (change.errors, "invalid")) if items]
            if counts or change.ignored_columns:
                lines.append((f"{SECTION_NAMES[change.section]}: {', '.join(counts) or 'no changes'}", Color.BASE))
            lines += [(f"  {error}", Color.RED) for error in change.errors]
            if change.ignored_columns:
                lines.append((f"  ignored columns: {', '.join(change.ignored_columns)}", Color.DARK))

        n_new, n_changed, n_missing, n_errors = (sum(len(getattr(change, name)) for change in changes)
                                                 for name in ("new", "changed", "missing", "errors"))
        if not (n_new or n_changed):
            lines.append(("nothing to add or update", Color.BASE))
        options = []
        if n_new or n_changed:
            options.append(Option("add & update", lambda: self._import_csv(changes), _components(n_new + n_changed)))
        if n_missing and n_errors:      # an invalid row could be one of the missing components
            lines.append((f"{n_missing} not in the file: they can be deleted only if no row is invalid", Color.DARK))
        elif n_missing:
            options.append(Option("replace all", lambda: self._confirm_replace(changes, n_missing),
                                  f"deletes {n_missing} not in the file"))
        options.append(Option("cancel", self.tools.pop))
        self.tools.append(Menu(f"Import {path.parent.name}/{path.name}", options, lines))

    def _confirm_replace(self, changes, n_missing):
        self.tools.append(Menu("Replace all", [
            Option("confirm", lambda: self._import_csv(changes, delete_missing=True)),
            Option("cancel", self.tools.pop)],
            [(f"This deletes {_components(n_missing)} not in the file.", Color.BASE)], selected=1))

    def _import_csv(self, changes, delete_missing=False):
        saved = transfer.import_csv(self.database, changes, delete_missing)
        self._back_to_tools(f"imported. The previous catalogue is in {transfer.full_path(saved)}")

    def _preview_db(self, path):
        sections = transfer.read_db(path)
        lines = [(f"{name}: {self.database.count(key)} -> {len(sections[key])}" if key in sections
                  else f"{name}: not in the file, kept", Color.BASE) for key, name in SECTION_NAMES.items()]
        self.tools.append(Menu(f"Import {path.parent.name}/{path.name}", [
            Option("replace everything", lambda: self._import_db(sections)),
            Option("cancel", self.tools.pop)], lines, selected=1))

    def _import_db(self, sections):
        saved = transfer.import_db(self.database, sections)
        self._back_to_tools(f"imported. The previous catalogue is in {transfer.full_path(saved)}")

# ___ DRAWING _____________________________________________
    def draw(self, pages):
        pages.left.erase()
        pages.right.erase()
        self.draw_title(pages.left)
        self._draw_contents(pages.left)
        self._draw_hints(pages.left)
        self._draw_tools(pages.right)
        self.dirty = False

    def _draw_contents(self, win):
        page_h, page_w = win.getmaxyx()
        x = self._margin(page_w)
        w = page_w - 2 * x
        self.contents.details_title = "qty"
        for option, key in zip(self.contents.options, SECTION_NAMES):
            option.detail = str(self.database.total_qty(key))

        y = 1 + len(self.large_word["text"].splitlines()) + 1
        h = page_h - y - 2
        gap = max(0, min(self.CONTENTS_GAP, h - len(self.contents.options) - 2))
        self.contents.draw(win, y + gap, x, h - gap, w, active=self.selecting and not self.on_tools)

    def _draw_tools(self, win):
        page_h, page_w = win.getmaxyx()
        x = self._margin(page_w)
        w = page_w - 2 * x
        credits_h = len(CREDITS) + 1 if page_h > 15 else 0
        top = 1 + max(0, min(self.TOOLS_GAP, (page_h - 15) // 2))
        bottom = page_h - 1 - credits_h

        message = wrap_lines([self.message], w) if self.message[0] else []
        message_h = len(message) + 1 if message else 0
        y = self.tools[-1].draw(win, top, x, bottom - top - message_h, w, active=self.selecting and self.on_tools)
        for n, (text, color) in enumerate(message, start=1):
            safe_addstr(win, y + n, x, text, color)
        y += message_h

        art = get_drawing(self.ART)
        if bottom - y >= art.h + 2 * self.ART_MARGIN and art.w <= page_w:
            art_y = min(y + (bottom - y - art.h) // 2 + self.ART_LOWER, bottom - art.h)
            art.draw(win, art_y, (page_w - art.w) // 2)
        if credits_h:
            for n, text in enumerate(CREDITS):
                if len(text) <= page_w:
                    safe_addstr(win, bottom + 1 + n, (page_w - len(text)) // 2, text, Color.DARK)

    def _margin(self, page_w):
        return min(self.SIDES_BORDER, page_w // 10)

    def _hints(self):
        if len(self.tools) > 1:
            return [("enter", "continue" if isinstance(self.tools[-1], TextInput) else "select"), ("esc", "back")]
        if not self.selecting:
            return [("↑↓", "select"), ("→", "import/export"), ("a/d", "section"), ("esc", "quit")]
        if self.on_tools:
            return [("enter", "select"), ("←", "sections"), ("esc", "back"), ("a/d", "section")]
        return [("enter", "open"), ("→", "import/export"), ("esc", "back"), ("a/d", "section")]


def _components(n) -> str:
    return f"{n} component{'' if n == 1 else 's'}"

def _age(path) -> str:
    days = (date.today() - date.fromtimestamp(path.stat().st_mtime)).days
    return "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"
