"""The places settings are kept."""

import sys
import types

import pytest

from snake.storage import BrowserStore, FileStore, MemoryStore, in_browser


def test_a_file_store_reads_back_what_was_written(tmp_path):
    store = FileStore(tmp_path / "a.txt")
    assert store.read() is None
    store.write("hello")
    assert store.read() == "hello"
    store.write("again")
    assert store.read() == "again"


def test_writing_leaves_no_temporary_file_behind(tmp_path):
    store = FileStore(tmp_path / "a.txt")
    store.write("one")
    store.write("two")
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]


def test_a_file_that_is_not_text_reads_as_nothing(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"\xff\xfe\x00\x01")
    assert FileStore(tmp_path / "a.txt").read() is None


def test_writing_where_there_is_no_folder_raises_oserror(tmp_path):
    with pytest.raises(OSError):
        FileStore(tmp_path / "missing" / "a.txt").write("x")


def test_a_memory_store_keeps_text():
    store = MemoryStore()
    assert store.read() is None
    store.write("x")
    assert store.read() == "x"


class FakeLocalStorage:
    def __init__(self, broken=False):
        self.items, self.broken = {}, broken

    def getItem(self, key):  # noqa: N802  (the browser's name)
        if self.broken:
            raise RuntimeError("storage is off")
        return self.items.get(key)

    def setItem(self, key, value):  # noqa: N802
        if self.broken:
            raise RuntimeError("storage is off")
        self.items[key] = value


@pytest.fixture
def browser(monkeypatch):
    """A stand-in for pygbag's `platform` module, which has `window.localStorage`."""

    def install(storage):
        fake = types.ModuleType("platform")
        fake.window = types.SimpleNamespace(localStorage=storage)  # ty: ignore[missing-attribute]
        monkeypatch.setitem(sys.modules, "platform", fake)

    return install


def test_a_browser_store_uses_local_storage_under_its_key(browser):
    storage = FakeLocalStorage()
    browser(storage)
    store = BrowserStore("k")
    assert store.read() is None
    store.write("v")
    assert storage.items == {"k": "v"} and store.read() == "v"


def test_a_browser_store_with_storage_switched_off_reads_nothing_and_write_raises_oserror(browser):
    browser(FakeLocalStorage(broken=True))
    store = BrowserStore("k")
    assert store.read() is None
    with pytest.raises(OSError):
        store.write("v")


def test_this_is_not_a_browser():
    assert not in_browser()
