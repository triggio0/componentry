import re


class Draft:
    """The component being added or edited: one text per field, plus the cursor.

    A field contains, in order of importance:
        1. what was typed there (or chosen between the suggestions)
        2. what can be deduced from the typed fields: autofill
        3. what there was at the beginning
    So the fields that were only deduced follow the code while it's being typed, the others don't.

    Left/right go through the suggestions that match what is being typed:
        [what was typed] -> suggestion 1 -> suggestion 2 -> ... -> [what was typed]

    The cursor goes through the fields, the buttons and, if has_drawing() is true, the drawing.
    """

    def __init__(self, texts: dict[str, str], autofill, suggest, tidy, has_drawing, defaults=()):
        self.initial = dict(texts)
        self.names = list(texts)
        self.pos = 0                    # index of the active field; then the buttons, the drawing
        self._autofill = autofill       # {field: typed text} -> {field: deduced text}
        self._suggest = suggest         # (field, what is being typed) -> list of texts
        self._tidy = tidy               # (field, text) -> text, when the cursor leaves the field
        self._has_drawing = has_drawing     # a function: it can depend on the texts
        self._defaults = set(defaults)      # fields whose initial text is replaced by what is typed

        self._typed = {name: text for name, text in texts.items() if text}
        self._forget_deducible()
        self._fill()
        self._enter_field()

# ___ TEXTS _______________________________________________
    def _forget_deducible(self):
        """When editing: the fields that are just what the others imply are not considered typed, so
        they change with them. The empty ones that would be filled in are: they must stay empty."""
        for name in reversed(self.names):       # the code is one of the first: it's the last to go
            others = {n: text for n, text in self._typed.items() if n != name}
            deduced = self._autofill(others).get(name, "")
            if deduced and deduced == self.initial[name]: self._typed = others
            elif deduced and not self.initial[name]: self._typed[name] = ""

    def _fill(self):
        self._deduced = self._autofill(self._typed)
        self.texts = {name: self._typed.get(name, self._deduced.get(name, self.initial[name]))
                      for name in self.names}

    def set_text(self, name, text):
        self._defaults.discard(name)
        self._typed[name] = text
        self._fill()
        # emptied, and there was nothing to refuse: as if it had never been typed
        if not text and not self.initial[name] and not self._deduced.get(name):
            del self._typed[name]

    @property
    def autofilled(self) -> set[str]:
        """Names of the fields that were filled in on their own."""
        return {name for name in self.names
                if name not in self._typed and self._deduced.get(name) and self.texts[name] != self.initial[name]}

    def changed(self):
        """Names of the fields whose text is different from the initial one."""
        return [name for name in self.names if self.texts[name] != self.initial[name]]

# ___ CURSOR ______________________________________________
    @property
    def field(self) -> str | None:
        """Name of the active field, None when the cursor is on the buttons or the drawing."""
        return self.names[self.pos] if self.pos < len(self.names) else None

    @property
    def on_buttons(self) -> bool:
        return self.pos == len(self.names)

    @property
    def on_drawing(self) -> bool:
        return self.pos > len(self.names)

    def move(self, step):
        """Cycles: field 0 -> field 1 -> ... -> buttons (-> drawing) -> field 0."""
        self._leave_field()
        n_stops = len(self.names) + (2 if self._has_drawing() else 1)
        self.pos = (self.pos + step) % n_stops
        self._enter_field()

    def go_to(self, name):
        self._leave_field()
        self.pos = self.names.index(name)
        self._enter_field()

    def go_to_buttons(self):
        self._leave_field()
        self.pos = len(self.names)
        self._enter_field()

    def _enter_field(self):
        self._find_suggestions("")      # nothing typed yet: all of them

    def _leave_field(self):
        if self.field in self._typed:
            tidied = self._tidy(self.field, self.texts[self.field])
            if tidied != self.texts[self.field]: self.set_text(self.field, tidied)

# ___ ACTIVE FIELD ________________________________________
    def type(self, ch):
        before = "" if self.field in self._defaults else self.texts[self.field]
        self.set_typed(before + ch)

    def backspace(self):
        self.set_typed(self.texts[self.field][:-1])

    def set_typed(self, text):
        self.set_text(self.field, text)
        self._find_suggestions(text)

    def cycle(self, step):
        if not self.has_suggestions: return
        self._option = (self._option + step) % len(self._options)
        self.set_text(self.field, self._options[self._option])

# ___ SUGGESTIONS _________________________________________
    def _find_suggestions(self, typed):
        """self._options: what is in the field now, then the suggestions."""
        self._query, self._option = typed, 0
        self._options = [""]
        if self.field is None: return
        current = self.texts[self.field]
        others = {name: text for name, text in self._typed.items() if name != self.field}
        deduced = self._autofill(others).get(self.field)
        found = ([deduced] if deduced else []) + self._suggest(self.field, typed)
        self._options = [current, *(text for text in best_matches(found, typed) if text != current)]

    @property
    def has_suggestions(self) -> bool:
        return len(self._options) > 1

    @property
    def suggestions(self) -> list[str]:
        """From the one that right would choose now on."""
        return self._options[self._option + 1:] or self._options[1:]

    @property
    def completes(self) -> bool:
        """True if what is being typed could still become one of the suggestions."""
        return bool(self._query) and self.has_suggestions

    @property
    def completion(self) -> str:
        """What is missing to get to the first suggestion, if it starts with what is being typed."""
        if not self._query or self._option or not self.has_suggestions: return ""
        first = self._options[1]
        return first[len(self._query):] if first.lower().startswith(self._query.lower()) else ""


def best_matches(texts, typed) -> list[str]:
    """The texts that contain what is being typed, without repetitions: first the ones that start with it.
    Spaces, dashes and case don't count: '100n' -> '100 nF', 'bzx84c' -> 'BZX84-C5V1'."""
    def simplify(text): return re.sub(r"[\s-]", "", text).lower()
    texts, typed = list(dict.fromkeys(texts)), simplify(typed)
    if not typed: return texts
    starting = [text for text in texts if simplify(text).startswith(typed)]
    containing = [text for text in texts if typed in simplify(text)[1:] and not simplify(text).startswith(typed)]
    return starting + containing
