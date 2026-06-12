#! python3  # noqa: E265

"""
Main plugin module.

Defines :class:`BdTopoRenderPlugin`, the class instantiated by QGIS when
the plugin is loaded. Responsible for registering menu entries, actions,
the settings page, and wiring everything together.
"""

# standard library
from functools import partial
from pathlib import Path

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import Qgis, QgsApplication, QgsSettings
from qgis.gui import QgisInterface
from qgis.PyQt.QtCore import QCoreApplication, QLocale, QTranslator, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon
from qgis.PyQt.QtWidgets import QAction

# project
from bd_topo_renderer.__about__ import (
    DIR_PLUGIN_ROOT,
    __icon_path__,
    __title__,
    __uri_homepage__,
)
from bd_topo_renderer.gui.dlg_main import BdTopoRenderDialog
from bd_topo_renderer.gui.dlg_help import BdTopoHelpDialog
from bd_topo_renderer.gui.dlg_settings import PlgOptionsFactory
from bd_topo_renderer.toolbelt.log_handler import PlgLogger


# ############################################################################
# ########## Classes ###############
# ##################################


class BdTopoRenderPlugin:
    """QGIS plugin entry point for BD Topo Render.

    Instantiated once by QGIS via ``classFactory`` when the plugin is
    enabled. Sets up all UI elements in :meth:`initGui` and tears them
    down in :meth:`unload`.

    Args:
        iface (QgisInterface): The QGIS interface instance injected by
            the plugin loader.

    Attributes:
        iface (QgisInterface): Reference to the QGIS interface.
        log (callable): Shortcut to :meth:`PlgLogger.log`.
        plugin_dir (str): Absolute path to the plugin root directory.
    """

    def __init__(self, iface: QgisInterface) -> None:
        self.iface = iface
        self.log = PlgLogger.log
        self.plugin_dir = str(DIR_PLUGIN_ROOT)
        self._main_dialog = None

        # i18n — load translation file matching the QGIS UI locale
        locale: str = QgsSettings().value(
            "locale/userLocale", QLocale().name()
        )[0:2]
        locale_path: Path = (
            DIR_PLUGIN_ROOT
            / "resources"
            / "i18n"
            / f"plugin_translation_{locale}.qm"
        )

        self.log(
            message=f"Locale: {locale} — translation file: {locale_path}",
            log_level=Qgis.MessageLevel.Info,
        )

        if locale_path.exists():
            self.translator = QTranslator()
            self.translator.load(str(locale_path.resolve()))
            QCoreApplication.installTranslator(self.translator)

    def initGui(self) -> None:
        """Set up all plugin UI elements.

        Called by QGIS after :meth:`__init__`. Registers:

        * A settings page under *Settings → Options*.
        * A *Generate project* action in the Plugins menu.
        * A *Settings* action in the Plugins menu.
        * A *Help* action in the Plugins menu and in the Help menu.
        """
        # Settings page in QGIS Options
        self.options_factory = PlgOptionsFactory()
        self.iface.registerOptionsWidgetFactory(self.options_factory)

        # --- Actions ---

        # Help
        self.action_help = QAction(
            QgsApplication.getThemeIcon("mActionHelpContents.svg"),
            self.tr("Help"),
            self.iface.mainWindow(),
        )
        self.action_help.triggered.connect(self._open_help_dialog)

        # Settings
        self.action_settings = QAction(
            QgsApplication.getThemeIcon("console/iconSettingsConsole.svg"),
            self.tr("Settings"),
            self.iface.mainWindow(),
        )
        self.action_settings.triggered.connect(
            lambda: self.iface.showOptionsDialog(
                currentPage="mOptionsPage{}".format(__title__)
            )
        )

        # Generate project (main action)
        self.action_generate = QAction(
            QIcon(str(__icon_path__)),
            self.tr("Generate BD TOPO® project…"),
            self.iface.mainWindow(),
        )
        self.action_generate.triggered.connect(self._open_main_dialog)

        # --- Plugins menu ---
        self.iface.addPluginToMenu(__title__, self.action_generate)
        self.iface.addPluginToMenu(__title__, self.action_settings)
        self.iface.addPluginToMenu(__title__, self.action_help)

        # --- Plugin menu icon ---
        plugin_menu = self.iface.pluginMenu()
        for action in plugin_menu.actions():
            if action.text() == __title__:
                action.setIcon(QIcon(str(__icon_path__)))
                break

        # --- Help menu ---
        self.iface.pluginHelpMenu().addSeparator()
        self.action_help_menu = QAction(
            QIcon(str(__icon_path__)),
            f"{__title__} — Documentation",
            self.iface.mainWindow(),
        )
        self.action_help_menu.triggered.connect(self._open_help_dialog)
        self.iface.pluginHelpMenu().addAction(self.action_help_menu)

    def tr(self, message: str) -> str:
        """Translate a UI string using the Qt translation API.

        Args:
            message (str): Source string to translate.

        Returns:
            str: Translated string, or the original string if no
                translation is available.
        """
        return QCoreApplication.translate(self.__class__.__name__, message)

    def unload(self) -> None:
        """Remove all plugin UI elements and free resources.

        Called by QGIS when the plugin is disabled or uninstalled.
        """
        # Plugins menu
        self.iface.removePluginMenu(__title__, self.action_generate)
        self.iface.removePluginMenu(__title__, self.action_settings)
        self.iface.removePluginMenu(__title__, self.action_help)

        # Settings page
        self.iface.unregisterOptionsWidgetFactory(self.options_factory)

        # Help menu
        if self.action_help_menu:
            self.iface.pluginHelpMenu().removeAction(self.action_help_menu)

        # Actions
        del self.action_generate
        del self.action_settings
        del self.action_help

        # Dialog
        if self._main_dialog:
            self._main_dialog.close()
            self._main_dialog = None

    def _open_main_dialog(self) -> None:
        """Instantiate and show the main generation dialog.

        A new :class:`~bd_topo_renderer.gui.dlg_main.BdTopoRenderDialog` is
        created on each call so that the dialog always opens in a clean state
        with settings freshly loaded from ``QgsSettings``.

        If the current QGIS project is not empty, the dialog constructor
        displays a warning and sets ``_project_valid`` to ``False``. In that
        case, ``exec()`` is not called and the dialog is discarded silently.
        """
        self._main_dialog = BdTopoRenderDialog(parent=self.iface.mainWindow())
        if self._main_dialog._project_valid:
            self._main_dialog.exec()

    def _open_help_dialog(self) -> None:
        """Instantiate and show the user documentation dialog.

        Opens :class:`~bd_topo_renderer.gui.dlg_help.BdTopoHelpDialog` on
        the index page. The dialog language is resolved automatically from
        the QGIS locale setting.
        """
        dlg = BdTopoHelpDialog(parent=self.iface.mainWindow())
        dlg.exec()
