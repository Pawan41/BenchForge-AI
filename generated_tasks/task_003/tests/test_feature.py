import io
import pytest
import click.termui


class DummyTTY(io.StringIO):
    def isatty(self):
        return True


class DummyNonTTY(io.StringIO):
    def isatty(self):
        return False


def test_hidden_cursor_interactive():
    stream = DummyTTY()
    with click.termui.hidden_cursor(file=stream):
        assert stream.getvalue() == "\033[?25l"
    assert stream.getvalue() == "\033[?25l\033[?25h"


def test_hidden_cursor_default_stream(monkeypatch):
    stream = DummyTTY()
    monkeypatch.setattr(click.termui.sys, "stdout", stream)
    with click.termui.hidden_cursor():
        assert stream.getvalue() == "\033[?25l"
    assert stream.getvalue() == "\033[?25l\033[?25h"


def test_hidden_cursor_non_interactive():
    stream = DummyNonTTY()
    with click.termui.hidden_cursor(file=stream):
        assert stream.getvalue() == ""
    assert stream.getvalue() == ""


def test_hidden_cursor_restores_on_exception():
    stream = DummyTTY()
    with pytest.raises(RuntimeError):
        with click.termui.hidden_cursor(file=stream):
            raise RuntimeError("boom")
    assert stream.getvalue() == "\033[?25l\033[?25h"


def test_hidden_cursor_restores_on_keyboard_interrupt():
    stream = DummyTTY()
    with pytest.raises(KeyboardInterrupt):
        with click.termui.hidden_cursor(file=stream):
            raise KeyboardInterrupt()
    assert stream.getvalue() == "\033[?25l\033[?25h"
