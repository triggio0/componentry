from .base import Section

class Cover(Section):
    """The closed book: purely decorative, see rendering/cover.py."""
    is_cover = True

    def handle_keypress(self, keypress):
        pass

    def draw(self, pages):
        self.dirty = False      # there are no pages to draw on
