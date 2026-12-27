import types

from snake import fullscreen


class Page:
    """Stands in for the browser's window."""

    def __init__(self, enabled=True, element=None):
        self.document = types.SimpleNamespace(fullscreenEnabled=enabled, fullscreenElement=element)
        self.asked = 0

    def toggle_fullscreen(self):
        self.asked += 1


def test_a_page_that_allows_fullscreen_is_available_and_one_that_does_not_is_not():
    assert fullscreen.available(Page(True))
    assert not fullscreen.available(Page(False))


def test_there_is_no_fullscreen_without_a_page():
    assert not fullscreen.available(object())  # no document on it
    assert not fullscreen.active(object())
    assert not fullscreen.toggle(object())


def test_it_says_when_the_page_is_fullscreen():
    assert not fullscreen.active(Page(element=None))
    assert fullscreen.active(Page(element=object()))


def test_toggle_asks_the_page_once():
    page = Page()
    assert fullscreen.toggle(page)
    assert page.asked == 1


def test_toggle_does_not_ask_a_page_that_forbids_it():
    page = Page(enabled=False)
    assert not fullscreen.toggle(page)
    assert page.asked == 0


def test_a_page_that_fails_when_asked_is_fine():
    class Broken(Page):
        def toggle_fullscreen(self):
            raise RuntimeError("not allowed")

    assert not fullscreen.toggle(Broken())
