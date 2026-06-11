#! python3  # noqa: E265

"""
Plugin settings page integrated into the QGIS Options dialog.

Registers a custom tab under *Settings → Options* in QGIS, where the user
can toggle debug mode, view the last saved plugin version, and navigate to
the help page or bug tracker.
"""

# standard library
import platform
from functools import partial
from pathlib import Path
from urllib.parse import quote

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import Qgis, QgsApplication
from qgis.gui import QgsOptionsPageWidget, QgsOptionsWidgetFactory
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon

# project
from bd_topo_renderer.__about__ import (
    __icon_path__,
    __title__,
    __uri_homepage__,
    __uri_tracker__,
    __version__,
)
from bd_topo_renderer.toolbelt.log_handler import PlgLogger
from bd_topo_renderer.toolbelt.preferences import PlgOptionsManager, PlgSettingsStructure

# Load UI at import time
FORM_CLASS, _ = uic.loadUiType(
    Path(__file__).parent / "{}.ui".format(Path(__file__).stem)
)


# ############################################################################
# ########## Classes ###############
# ##################################


class ConfigOptionsPage(FORM_CLASS, QgsOptionsPageWidget):
    """Settings widget embedded in the QGIS Options dialog.

    Displayed under a dedicated tab labelled with the plugin title.
    Handles loading, applying, and resetting plugin preferences.

    Args:
        parent: Qt parent widget provided by QGIS options framework.
    """

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.log = PlgLogger.log
        self.plg_settings = PlgOptionsManager()

        self.setupUi(self)
        self.setObjectName("mOptionsPage{}".format(__title__))

        # Pre-fill a bug report URL with system context
        report_context = quote(
            "> Reported from plugin settings\n\n"
            f"- OS: {platform.system()} {platform.release()}_{platform.version()}\n"
            f"- QGIS: {Qgis.QGIS_VERSION}\n"
            f"- Plugin: {__version__}\n"
        )

        # Header
        self.lbl_title.setText(f"{__title__} — {__version__}")

        # Button icons and connections
        self.btn_help.setIcon(
            QIcon(QgsApplication.iconPath("mActionHelpContents.svg"))
        )
        self.btn_help.pressed.connect(
            partial(QDesktopServices.openUrl, QUrl(__uri_homepage__))
        )

        self.btn_report.setIcon(
            QIcon(QgsApplication.iconPath("console/iconSyntaxErrorConsole.svg"))
        )
        self.btn_report.pressed.connect(
            partial(
                QDesktopServices.openUrl,
                QUrl(
                    f"{__uri_tracker__}/-/issues/new?"
                    f"issue[description]={report_context}"
                ),
            )
        )

        self.btn_reset.setIcon(QIcon(QgsApplication.iconPath("mActionUndo.svg")))
        self.btn_reset.pressed.connect(self.reset_settings)

        self.load_settings()

    def apply(self) -> None:
        """Persist settings when the QGIS Options dialog is accepted.

        Called automatically by the QGIS options framework when the user
        clicks *OK* or *Apply* in the Options dialog.
        """
        settings = self.plg_settings.get_plg_settings()
        settings.debug_mode = self.opt_debug.isChecked()
        settings.version = __version__
        self.plg_settings.save_from_object(settings)

        self.log(
            message="Settings saved.",
            log_level=Qgis.MessageLevel.Info,
        )

    def load_settings(self) -> None:
        """Populate the form with values from ``QgsSettings``."""
        settings = self.plg_settings.get_plg_settings()
        self.opt_debug.setChecked(settings.debug_mode)
        self.lbl_version_saved_value.setText(settings.version)

    def reset_settings(self) -> None:
        """Reset all settings to their default values and refresh the form."""
        default_settings = PlgSettingsStructure()
        self.plg_settings.save_from_object(default_settings)
        self.load_settings()


class PlgOptionsFactory(QgsOptionsWidgetFactory):
    """Factory that registers :class:`ConfigOptionsPage` with QGIS.

    QGIS calls :meth:`createWidget` to instantiate the settings page
    whenever the user opens the Options dialog.
    """

    def __init__(self) -> None:
        super().__init__()

    def icon(self) -> QIcon:
        """Return the plugin icon for use as the tab icon.

        Returns:
            QIcon: Icon loaded from the plugin's ``resources/images/`` folder.
        """
        return QIcon(str(__icon_path__))

    def createWidget(self, parent) -> ConfigOptionsPage:
        """Instantiate and return the settings page widget.

        Args:
            parent: Qt parent provided by the QGIS options dialog.

        Returns:
            ConfigOptionsPage: The settings page widget.
        """
        return ConfigOptionsPage(parent)

    def title(self) -> str:
        """Return the tab label shown in the QGIS Options dialog.

        Returns:
            str: Plugin title from ``__about__``.
        """
        return __title__

    def helpId(self) -> str:
        """Return the URL opened when the user clicks the help button.

        Returns:
            str: Plugin homepage URL from ``__about__``.
        """
        return __uri_homepage__
