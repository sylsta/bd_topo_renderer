#! python3  # noqa: E265

"""
User documentation dialog for BD Topo Render.

Displays the user guide as rendered Markdown inside a ``QTextBrowser`` widget.
The language is selected automatically from the QGIS locale setting:
French (``fr``) when QGIS is set to French, English for all other locales.

Navigation is provided by three named-page buttons (Home, Installation, Usage)
and Back / Forward history buttons.
"""

# standard library
from pathlib import Path

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import QgsSettings
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtWidgets import QDialog

# project
from bd_topo_renderer.__about__ import DIR_PLUGIN_ROOT, __title__

# Load UI at import time
FORM_CLASS, _ = uic.loadUiType(
    Path(__file__).parent / "{}.ui".format(Path(__file__).stem)
)

# ############################################################################
# ########## Constants #############
# ##################################

# Root directory for user documentation
_DOCS_ROOT: Path = DIR_PLUGIN_ROOT / "docs" / "user"

# Page filenames (language-agnostic)
_PAGES: dict[str, str] = {
    "index": "index.md",
    "installation": "installation.md",
    "usage": "usage.md",
}


# ############################################################################
# ########## Classes ###############
# ##################################


class BdTopoHelpDialog(FORM_CLASS, QDialog):
    """Modal dialog displaying the BD Topo Render user guide.

    Renders Markdown files from ``docs/user/{locale}/`` using
    ``QTextBrowser.setMarkdown()``, available from Qt 5.14 (QGIS 3.40+).

    The locale is resolved once at construction time from
    ``QgsSettings locale/userLocale``. French is used when the locale starts
    with ``fr``; English is used for all other locales.

    An internal history stack enables Back / Forward navigation between pages.

    Args:
        parent: Qt parent widget, typically ``iface.mainWindow()``.
        start_page (str): Key of the page to display on open.
            Must be one of ``"index"``, ``"installation"``, ``"usage"``.
            Defaults to ``"index"``.

    Examples:
        >>> dlg = BdTopoHelpDialog(parent=iface.mainWindow())
        >>> dlg.exec()
    """

    def __init__(self, parent=None, start_page: str = "index") -> None:
        super().__init__(parent)
        self.setupUi(self)
        self.setWindowTitle(f"{__title__} — Help")

        # Resolve locale once
        locale = QgsSettings().value("locale/userLocale", "en")
        self._lang = "fr" if str(locale).startswith("fr") else "en"
        self._docs_dir: Path = _DOCS_ROOT / self._lang

        # Navigation history: list of page keys, current position
        self._history: list[str] = []
        self._history_pos: int = -1

        # Connect signals
        self.btn_index.clicked.connect(lambda: self._navigate("index"))
        self.btn_installation.clicked.connect(lambda: self._navigate("installation"))
        self.btn_usage.clicked.connect(lambda: self._navigate("usage"))
        self.btn_back.clicked.connect(self._go_back)
        self.btn_forward.clicked.connect(self._go_forward)
        self.btn_close.clicked.connect(self.accept)
        self.txt_content.anchorClicked.connect(self._on_link_clicked)

        # Translate navigation buttons when locale is French
        if self._lang == "fr":
            self.btn_index.setText("Accueil")
            self.btn_usage.setText("Utilisation")
            self.btn_back.setToolTip("Précédent")
            self.btn_forward.setToolTip("Suivant")
            self.btn_close.setText("Fermer")
            self.setWindowTitle(f"{__title__} — Aide")

        # Load start page
        self._navigate(start_page)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _resolve_page_key(self, filename: str) -> str | None:
        """Return the page key matching a filename, or ``None`` if not found.

        Args:
            filename (str): Bare filename, e.g. ``"usage.md"``.

        Returns:
            str | None: Matching key from ``_PAGES``, or ``None``.
        """
        for key, fname in _PAGES.items():
            if fname == filename:
                return key
        return None

    def _load_page(self, page_key: str) -> None:
        """Load and render a Markdown page into the ``QTextBrowser``.

        Reads the ``.md`` file for ``page_key`` from the locale-specific
        docs directory and passes the content to
        ``QTextBrowser.setMarkdown()``.

        If the file is not found, an error message is displayed instead.

        Args:
            page_key (str): Key of the page to load.
                Must be one of ``"index"``, ``"installation"``, ``"usage"``.
        """
        md_path = self._docs_dir / _PAGES.get(page_key, "index.md")

        if md_path.exists():
            content = md_path.read_text(encoding="utf-8")
            self.txt_content.setMarkdown(content)
        else:
            self.txt_content.setMarkdown(
                f"# Error\n\nDocumentation file not found:\n\n`{md_path}`"
            )

        self.txt_content.verticalScrollBar().setValue(0)
        self._update_nav_buttons()

    def _navigate(self, page_key: str) -> None:
        """Navigate to a page, pushing it onto the history stack.

        If the current position is not at the end of the history list
        (i.e. the user went back), forward history is discarded before
        pushing the new page.

        Args:
            page_key (str): Key of the page to navigate to.
        """
        # Discard forward history when navigating to a new page
        if self._history_pos < len(self._history) - 1:
            self._history = self._history[: self._history_pos + 1]

        self._history.append(page_key)
        self._history_pos = len(self._history) - 1
        self._load_page(page_key)

    def _go_back(self) -> None:
        """Navigate to the previous page in history."""
        if self._history_pos > 0:
            self._history_pos -= 1
            self._load_page(self._history[self._history_pos])

    def _go_forward(self) -> None:
        """Navigate to the next page in history."""
        if self._history_pos < len(self._history) - 1:
            self._history_pos += 1
            self._load_page(self._history[self._history_pos])

    def _update_nav_buttons(self) -> None:
        """Enable or disable Back / Forward buttons based on history position."""
        self.btn_back.setEnabled(self._history_pos > 0)
        self.btn_forward.setEnabled(self._history_pos < len(self._history) - 1)

    def _on_link_clicked(self, url: QUrl) -> None:
        """Handle link clicks inside the ``QTextBrowser``.

        Internal links (relative ``.md`` filenames) are resolved to page
        keys and loaded directly. External URLs are ignored.

        Args:
            url (QUrl): The URL of the clicked anchor.
        """
        filename = url.toString()

        # Only handle relative .md links
        if filename.endswith(".md") and not filename.startswith("http"):
            page_key = self._resolve_page_key(filename)
            if page_key:
                self._navigate(page_key)
