#! python3  # noqa: E265

"""
Main dialog for BD Topo Render.

Presents a simple modal dialog that lets the user:

1. Choose the BD TOPO® source format (GeoPackage or SHP folder tree) via
   radio buttons.
2. Browse to the corresponding file or folder.
3. Click OK to trigger project generation.

The dialog also restores and persists the last used format and path via
:class:`~bd_topo_render.toolbelt.preferences.PlgOptionsManager`.
"""

# standard library
from pathlib import Path

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import QgsProject
from qgis.PyQt import uic
from qgis.PyQt.QtWidgets import QDialog, QFileDialog, QMessageBox

# project
from bd_topo_render.__about__ import __title__
from bd_topo_render.logic.project_generator import BdTopoProjectGenerator, SourceFormat
from bd_topo_render.toolbelt.log_handler import PlgLogger
from bd_topo_render.toolbelt.preferences import PlgOptionsManager

# Load UI definition at import time (compatible with both Qt5 and Qt6
# because we go through qgis.PyQt.uic, not PyQt5/PyQt6 directly).
FORM_CLASS, _ = uic.loadUiType(
    Path(__file__).parent / "{}.ui".format(Path(__file__).stem)
)


# ############################################################################
# ########## Classes ###############
# ##################################


class BdTopoRenderDialog(FORM_CLASS, QDialog):
    """Modal dialog for BD TOPO® source selection and project generation.

    The dialog is intentionally lightweight: all generation logic lives
    in :class:`~bd_topo_render.logic.project_generator.BdTopoProjectGenerator`.
    The dialog's only responsibilities are:

    * Rendering the UI and restoring the last saved state.
    * Validating that the current QGIS project is empty before proceeding.
    * Collecting user input and delegating to the generator.
    * Persisting the chosen format and path for the next session.

    Args:
        parent: Qt parent widget, typically ``iface.mainWindow()``.

    Examples:
        >>> dlg = BdTopoRenderDialog(parent=iface.mainWindow())
        >>> dlg.exec()
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setupUi(self)
        self.setWindowTitle(__title__)

        self.log = PlgLogger.log
        self._settings = PlgOptionsManager()

        # Connect signals
        self.radio_gpkg.toggled.connect(self._on_format_changed)
        self.radio_shp.toggled.connect(self._on_format_changed)
        self.btn_browse.clicked.connect(self._on_browse)
        self.button_box.accepted.connect(self._on_accepted)
        self.button_box.rejected.connect(self.reject)

        # Restore last session state
        self._restore_settings()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _restore_settings(self) -> None:
        """Restore the last saved format and path from ``QgsSettings``.

        Sets the radio buttons and path field to the values saved during
        the previous plugin session.
        """
        settings = self._settings.get_plg_settings()

        if settings.last_source_format == SourceFormat.SHP.value:
            self.radio_shp.setChecked(True)
            self.lne_path.setText(settings.last_shp_dir)
        else:
            self.radio_gpkg.setChecked(True)
            self.lne_path.setText(settings.last_gpkg_path)

        self._update_placeholder()

    def _save_settings(self) -> None:
        """Persist the current format and path to ``QgsSettings``."""
        fmt = self._current_format()
        path = self.lne_path.text().strip()

        self._settings.set_value_from_key("last_source_format", fmt.value)
        if fmt == SourceFormat.GPKG:
            self._settings.set_value_from_key("last_gpkg_path", path)
        else:
            self._settings.set_value_from_key("last_shp_dir", path)

    def _current_format(self) -> SourceFormat:
        """Return the :class:`SourceFormat` matching the selected radio button.

        Returns:
            SourceFormat: ``SourceFormat.GPKG`` when the GeoPackage radio is
                checked, ``SourceFormat.SHP`` otherwise.
        """
        return SourceFormat.GPKG if self.radio_gpkg.isChecked() else SourceFormat.SHP

    def _update_placeholder(self) -> None:
        """Update the path field placeholder text to match the selected format."""
        if self._current_format() == SourceFormat.GPKG:
            self.lne_path.setPlaceholderText(
                self.tr("Select a GeoPackage file (.gpkg)…")
            )
        else:
            self.lne_path.setPlaceholderText(
                self.tr("Select the BD TOPO® SHP root folder…")
            )

    def _project_is_empty(self) -> bool:
        """Check that the current QGIS project contains no layers.

        Returns:
            bool: ``True`` when the project has no map layers, ``False``
                otherwise.
        """
        return len(QgsProject.instance().mapLayers()) == 0

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_format_changed(self) -> None:
        """React to a radio button toggle.

        Clears the path field and updates the placeholder text so the
        user is not misled by a path from the previously selected format.
        """
        self.lne_path.clear()
        self._update_placeholder()

    def _on_browse(self) -> None:
        """Open a native file or folder picker based on the selected format.

        For GeoPackage, opens a file picker filtered to ``*.gpkg``.
        For SHP, opens a directory picker.
        Stores the selection in the path line edit.
        """
        fmt = self._current_format()

        if fmt == SourceFormat.GPKG:
            path, _ = QFileDialog.getOpenFileName(
                self,
                self.tr("Select a BD TOPO® GeoPackage"),
                self.lne_path.text() or "",
                self.tr("GeoPackage files (*.gpkg);;All files (*)"),
            )
        else:
            path = QFileDialog.getExistingDirectory(
                self,
                self.tr("Select the BD TOPO® SHP root folder"),
                self.lne_path.text() or "",
            )

        if path:
            self.lne_path.setText(path)

    def _on_accepted(self) -> None:
        """Validate inputs and run project generation on OK click.

        Validation steps (in order):

        1. Reject if the current QGIS project is not empty (shows a
           ``QMessageBox`` and does not close the dialog).
        2. Reject if no path has been entered.
        3. Reject if the supplied path does not exist.

        On successful validation, delegates to
        :class:`~bd_topo_render.logic.project_generator.BdTopoProjectGenerator`,
        persists settings, and closes the dialog.
        """
        # Guard: project must be empty
        if not self._project_is_empty():
            QMessageBox.warning(
                self,
                self.tr("Non-empty project"),
                self.tr(
                    "The current QGIS project is not empty.\n\n"
                    "Please create a new empty project before using "
                    "BD Topo Render."
                ),
            )
            return  # keep dialog open

        # Guard: path must be provided
        path_str = self.lne_path.text().strip()
        if not path_str:
            QMessageBox.warning(
                self,
                self.tr("No path selected"),
                self.tr("Please select a data source before clicking OK."),
            )
            return

        # Guard: path must exist on disk
        source_path = Path(path_str)
        if not source_path.exists():
            QMessageBox.warning(
                self,
                self.tr("Path not found"),
                self.tr(
                    "The selected path does not exist:\n{path}"
                ).format(path=path_str),
            )
            return

        # All checks passed — run generation
        fmt = self._current_format()
        self.log(
            message=f"Generating project — format: {fmt.value}, path: {source_path}",
            log_level=0,  # Info
        )

        generator = BdTopoProjectGenerator(
            source_format=fmt,
            source_path=source_path,
        )
        success, message = generator.generate()

        if success:
            self._save_settings()
            self.accept()
        else:
            QMessageBox.critical(
                self,
                self.tr("Generation failed"),
                self.tr("Project generation failed:\n{msg}").format(msg=message),
            )
            # keep dialog open so the user can correct the input
