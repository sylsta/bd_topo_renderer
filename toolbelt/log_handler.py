#! python3  # noqa: E265

"""
Plugin logging handler.

Provides a unified logging facility that writes to both the QGIS
message log panel and optionally to the QGIS message bar.
"""

# standard library
import logging
from functools import partial
from typing import Callable, Literal, Optional, Union

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import Qgis, QgsMessageLog, QgsMessageOutput
from qgis.gui import QgsMessageBar
from qgis.PyQt.QtWidgets import QPushButton, QWidget
from qgis.utils import iface

# project
import bd_topo_renderer.toolbelt.preferences as plg_prefs_hdlr
from bd_topo_renderer.__about__ import __title__


# ############################################################################
# ########## Classes ###############
# ##################################


class PlgLogger(logging.Handler):
    """Python logging handler supercharged with QGIS-specific methods.

    Wraps both ``QgsMessageLog`` (persistent panel) and ``QgsMessageBar``
    (transient banner above the map canvas) behind a single ``log()`` call.
    """

    @staticmethod
    def log(
        message: str,
        application: str = __title__,
        log_level: Union[
            Qgis.MessageLevel, Literal[0, 1, 2, 3, 4]
        ] = Qgis.MessageLevel.Info,
        push: bool = False,
        duration: Optional[int] = None,
        button: bool = False,
        button_text: Optional[str] = None,
        button_more_text: Optional[str] = None,
        button_connect: Optional[Callable] = None,
        parent_location: Optional[QWidget] = None,
    ) -> None:
        """Send a message to the QGIS log panel and optionally to the message bar.

        When debug mode is disabled, only warnings (level 1) and critical
        messages (level 2) — or any message with ``push=True`` — are emitted.
        Info, success and no-level messages are silently discarded unless
        debug mode is active.

        Args:
            message (str): Text to display. Non-string values are cast to str.
            application (str): Tag shown in the QGIS log panel.
                Defaults to the plugin title defined in ``__about__``.
            log_level (Union[Qgis.MessageLevel, Literal[0,1,2,3,4]]):
                Severity level. Accepts ``Qgis.MessageLevel`` enum values or
                their integer equivalents (0=Info, 1=Warning, 2=Critical,
                3=Success, 4=NoLevel). Defaults to ``Qgis.MessageLevel.Info``.
            push (bool): If ``True``, also display a banner in the QGIS
                message bar. Defaults to ``False``.
            duration (Optional[int]): Banner display duration in seconds.
                ``0`` means the user must dismiss it manually.
                If ``None``, duration is computed as ``(log_level + 1) * 3``.
            button (bool): If ``True`` and ``push=True``, add a button widget
                to the message bar banner. Defaults to ``False``.
            button_text (Optional[str]): Label for the button.
                Falls back to ``"More..."`` if not provided.
            button_more_text (Optional[str]): Detailed text shown in a
                ``QgsMessageOutput`` dialog when the button is clicked and
                ``button_connect`` is not provided.
            button_connect (Optional[Callable]): Callable connected to the
                button's ``clicked`` signal. If ``None``, a
                ``QgsMessageOutput`` dialog is used instead.
            parent_location (Optional[QWidget]): Parent widget that may
                contain a ``QgsMessageBar`` child. Falls back to the main
                QGIS message bar when ``None`` or when no bar is found.

        Examples:
            >>> PlgLogger.log("Project loaded", log_level=Qgis.MessageLevel.Info)
            >>> PlgLogger.log(
            ...     "File not found",
            ...     log_level=Qgis.MessageLevel.Critical,
            ...     push=True,
            ... )
        """
        # if not debug mode and not push, discard INFO, SUCCESS and TEST
        debug_mode = plg_prefs_hdlr.PlgOptionsManager.get_plg_settings().debug_mode
        if not debug_mode and not push and (log_level < 1 or log_level > 2):
            return

        # normalise log_level to Qgis.MessageLevel
        if isinstance(log_level, int):
            log_level = Qgis.MessageLevel(log_level)

        # ensure message is a string
        if not isinstance(message, str):
            try:
                message = str(message)
            except Exception as err:
                err_msg = "Log message must be a string, not: {}. Trace: {}".format(
                    type(message), err
                )
                logging.error(err_msg)
                message = err_msg

        # write to QGIS messages panel
        QgsMessageLog.logMessage(
            message=message, tag=application, notifyUser=push, level=log_level
        )

        # optionally push to the QGIS message bar
        if push and iface is not None:
            msg_bar = None

            if parent_location and isinstance(parent_location, QWidget):
                msg_bar = parent_location.findChild(QgsMessageBar)

            if not msg_bar:
                msg_bar = iface.messageBar()

            if duration is None:
                duration = (log_level + 1) * 3

            if button:
                notification = iface.messageBar().createMessage(
                    title=application, text=message
                )
                widget_button = QPushButton(button_text or "More...")
                if button_connect:
                    widget_button.clicked.connect(button_connect)
                else:
                    mini_dlg: QgsMessageOutput = QgsMessageOutput.createMessageOutput()
                    mini_dlg.setTitle(application)
                    mini_dlg.setMessage(
                        f"{message}\n{button_more_text}",
                        QgsMessageOutput.MessageType.MessageText,
                    )
                    widget_button.clicked.connect(partial(mini_dlg.showMessage, False))

                notification.layout().addWidget(widget_button)
                msg_bar.pushWidget(
                    widget=notification, level=log_level, duration=duration
                )
            else:
                msg_bar.pushMessage(
                    title=application,
                    text=message,
                    level=log_level,
                    duration=duration,
                )
