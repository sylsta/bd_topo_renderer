#! python3  # noqa: E265

"""
Main dialog for BD Topo Render.

Presents a simple modal dialog that lets the user:

1. Choose the BD TOPO® source format (GeoPackage or SHP folder tree) via
   radio buttons.
2. Browse to the corresponding file or folder.
3. Click OK to:
   a. Choose a save path for the generated project (``.qgz``).
   b. Generate the project and save it to that path.

The dialog checks that the current QGIS project is empty **before**
displaying itself. If not, it shows a warning and aborts immediately.

The dialog also restores and persists the last used format and path via
:class:`~bd_topo_renderer.toolbelt.preferences.PlgOptionsManager`.
"""

# standard library
from pathlib import Path

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import QgsProject
from qgis.PyQt import uic
from qgis.PyQt.QtWidgets import QDialog, QFileDialog, QMessageBox

# project
from bd_topo_renderer.__about__ import __title__
from bd_topo_renderer.logic.project_generator import BdTopoProjectGenerator, SourceFormat
from bd_topo_renderer.toolbelt.log_handler import PlgLogger
from bd_topo_renderer.toolbelt.preferences import PlgOptionsManager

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
    in :class:`~bd_topo_renderer.logic.project_generator.BdTopoProjectGenerator`.
    The dialog's responsibilities are:

    * Checking that the current QGIS project is empty before showing itself.
    * Rendering the UI and restoring the last saved state.
    * Collecting user input (source format + path).
    * On OK: asking the user for a ``.qgz`` save path, then delegating
      generation and saving to the generator.
    * Persisting the chosen format and source path for the next session.

    Args:
        parent: Qt parent widget, typically ``iface.mainWindow()``.

    Attributes:
        _project_valid (bool): Set to ``False`` when the current QGIS project
            is not empty. The caller must check this flag after instantiation
            and discard the dialog when ``False``.

    Examples:
        >>> dlg = BdTopoRenderDialog(parent=iface.mainWindow())
        >>> if dlg._project_valid:
        ...     dlg.exec()
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setupUi(self)
        self.setWindowTitle(__title__)

        self.log = PlgLogger.log
        self._settings = PlgOptionsManager()

        # Guard: project must be empty before the dialog is even shown.
        # If the check fails, _project_valid is set to False and __init__
        # returns early. The caller must check this flag and not call exec().
        self._project_valid = self._check_project_empty()
        if not self._project_valid:
            return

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

    def _check_project_empty(self) -> bool:
        """Verify the current QGIS project is empty.

        If the project contains layers, displays a ``QMessageBox.warning``
        and returns ``False`` so the caller can abort before calling
        ``exec()``.

        Returns:
            bool: ``True`` when the project has no map layers,
                ``False`` otherwise.
        """
        if len(QgsProject.instance().mapLayers()) == 0:
            return True

        QMessageBox.warning(
            self.parent(),
            self.tr("Non-empty project"),
            self.tr(
                "The current QGIS project is not empty.\n\n"
                "Please create a new empty project before using "
                "BD Topo Render."
            ),
        )
        return False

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
        """Persist the current format and source path to ``QgsSettings``."""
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

    def _ask_save_path(self) -> Path | None:
        """Open a save dialog for the user to choose the output ``.qgz`` path.

        The dialog is pre-populated with the last used save directory stored
        in ``QgsSettings`` (key ``last_save_dir``), falling back to the user's
        home directory.

        Returns:
            Path: Absolute path to the chosen ``.qgz`` file, with the
                extension enforced even if the user omitted it.
            None: When the user cancels the dialog.
        """
        last_save_dir = self._settings.get_value_from_key(
            "last_save_dir", default=str(Path.home())
        )

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("Save BD TOPO® project as…"),
            last_save_dir,
            self.tr("QGIS project compressed (*.qgz);;All files (*)"),
        )

        if not save_path:
            return None

        path = Path(save_path)
        if path.suffix.lower() != ".qgz":
            path = path.with_suffix(".qgz")

        # Persist the chosen directory for next time
        self._settings.set_value_from_key("last_save_dir", str(path.parent))

        return path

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
        """Validate inputs, ask for save path, then generate and save the project.

        Steps performed in order:

        1. Validate that a source path has been entered and exists on disk.
        2. Ask the user for a ``.qgz`` save path. Abort silently if cancelled.
        3. Delegate project generation to
           :class:`~bd_topo_renderer.logic.project_generator.BdTopoProjectGenerator`.
        4. Save the generated project to the chosen ``.qgz`` path.
        5. Persist source format and path to ``QgsSettings``.
        6. Close the dialog on success, or keep it open on failure.
        """
        # Guard: source path must be provided
        path_str = self.lne_path.text().strip()
        if not path_str:
            QMessageBox.warning(
                self,
                self.tr("No path selected"),
                self.tr("Please select a data source before clicking OK."),
            )
            return

        # Guard: source path must exist on disk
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

        # Ask for the .qgz save destination before doing any work
        save_path = self._ask_save_path()
        if save_path is None:
            # User cancelled the save dialog — do nothing, keep dialog open
            return

        # Generate the project
        fmt = self._current_format()
        self.log(
            message=(
                f"Generating project — format: {fmt.value}, "
                f"source: {source_path}, destination: {save_path}"
            ),
            log_level=0,  # Info
        )

        generator = BdTopoProjectGenerator(
            source_format=fmt,
            source_path=source_path,
        )
        success, message = generator.generate()

        if not success:
            QMessageBox.critical(
                self,
                self.tr("Generation failed"),
                self.tr("Project generation failed:\n{msg}").format(msg=message),
            )
            return  # keep dialog open

        # Save the project to the chosen .qgz path
        saved = QgsProject.instance().write(str(save_path))
        if not saved:
            QMessageBox.critical(
                self,
                self.tr("Save failed"),
                self.tr(
                    "The project was generated but could not be saved to:\n{path}"
                ).format(path=save_path),
            )
            return  # keep dialog open

        # Update the project filename in memory so that the QGIS title bar
        # reflects the saved path rather than the temporary file name used
        # during generation.
        QgsProject.instance().setFileName(str(save_path))

        self._save_settings()
        self.accept()
