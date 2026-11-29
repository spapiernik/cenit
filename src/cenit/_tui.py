"""Textual table explorer for CENIT values."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import DataTable, Footer, Header, Static

from .view import _Config


class CenitExplorer(App[None]):
    CSS = """
    .heading {
        text-style: bold;
        padding: 1 2;
    }

    .section-title {
        text-style: bold;
        padding: 1 2 0 2;
    }

    .grid {
        height: auto;
        max-height: 18;
        margin: 0 2 1 2;
    }
    """

    BINDINGS = [("q", "quit", "Quit")]

    def __init__(self, config: _Config, value: object) -> None:
        super().__init__()
        self._config = config
        self._sections = tuple(
            section for section in config._sections(value) if section.columns
        )
        self.title = config.title or "CENIT data"

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll():
            yield Static(self.title, classes="heading")
            for section in self._sections:
                yield Static(section.title, classes="section-title")
                table = DataTable(
                    show_header=self._config.headers,
                    show_row_labels=False,
                    zebra_stripes=True,
                    cell_padding=1,
                    classes="grid",
                )
                table.add_columns(*(label for _, label in section.columns))
                table.add_rows(section.rows)
                table.border_title = section.title
                table.border_subtitle = f"{len(section.rows)} row(s)"
                yield table
            if not self._sections:
                yield Static("No data to display", classes="heading")
        yield Footer()


def run_explorer(config: _Config, value: object) -> None:
    """Run the Textual explorer for ``value``."""
    CenitExplorer(config, value).run()
