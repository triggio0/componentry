class Draft:
    """The component being added or edited: one text per field, plus the cursor.

    Every field starts as a text input; left/right then go through its suggestions:
        [what was typed] -> suggestion 1 -> suggestion 2 -> ... -> [what was typed]
    Typing on top of a suggestion turns it into the new typed text.
    """

    def __init__(self, texts: dict[str, str], get_suggestions):
        self.texts = dict(texts)
        self.initial = dict(texts)
        self.names = list(texts)
        self.pos = 0                    # index of the active field; len(names) = on the buttons
        self._get_suggestions = get_suggestions     # field name -> list of texts
        self._load_options()

    @property
    def field(self) -> str | None:
        """Name of the active field, None when the cursor is on the buttons."""
        return self.names[self.pos] if self.pos < len(self.names) else None

    @property
    def has_suggestions(self):
        return len(self._options) > 1

    def changed(self):
        """Names of the fields whose text is different from the initial one."""
        return [name for name in self.names if self.texts[name] != self.initial[name]]

    # cursor
    def move(self, step):
        """Cycles: field 0 -> field 1 -> ... -> buttons -> field 0."""
        self.pos = (self.pos + step) % (len(self.names) + 1)
        self._load_options()

    def go_to(self, name):
        self.pos = self.names.index(name)
        self._load_options()

    # active field
    def type(self, ch):
        self.set_typed(self.texts[self.field] + ch)

    def backspace(self):
        self.set_typed(self.texts[self.field][:-1])

    def cycle(self, step):
        self._option = (self._option + step) % len(self._options)
        self.texts[self.field] = self._options[self._option]

    def set_typed(self, text):
        self.texts[self.field] = text
        self._build_options()

    def _load_options(self):
        self._suggestions = self._get_suggestions(self.field) if self.field else []
        self._build_options()

    def _build_options(self):
        typed = self.texts[self.field] if self.field else ""
        self._options = [typed] + [s for s in self._suggestions if s != typed]
        self._option = 0
