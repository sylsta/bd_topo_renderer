#! python3  # noqa: E265

"""
BD TOPO® project generator.

This module is the core of the plugin. It reads a bundled QGS template,
substitutes all data source paths with the user-supplied path, then loads
the resulting project into the current QGIS instance.

Two source formats are supported:

* **GeoPackage** (``SourceFormat.GPKG``): the user supplies a single ``.gpkg``
  file. Every ``<datasource>`` entry in the template is replaced so that its
  file path points to the supplied GeoPackage while retaining the original
  ``|layername=`` and ``|subset=`` qualifiers.

* **SHP** (``SourceFormat.SHP``): the user supplies the root directory of the
  IGN BD TOPO® SHP folder tree. Two sub-formats are supported and detected
  automatically by inspecting the folder structure:

  - **BD TOPO® v3.x**: folders named ``TRANSPORT/``, ``BATI/``, etc.
    Detected by the presence of a ``TRANSPORT`` subfolder.
    Uses ``template_shp.qgs``.
  - **BD TOPO® v2.x**: folders prefixed with letters, e.g.
    ``A_RESEAU_ROUTIER/``, ``E_BATI/``, etc.
    Detected by the presence of an ``A_RESEAU_ROUTIER`` subfolder.
    Uses ``template_shp_v2.qgs``.

  If neither signature folder is found, generation is aborted with an
  explicit error message.

The substitution operates directly on the XML text of the template file so
that all layer styles, rendering rules and scale-based visibility settings
defined in the template are preserved without modification.
"""

# standard library
import re
from enum import Enum
from pathlib import Path

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import Qgis, QgsProject
from qgis.utils import iface

# project
from bd_topo_renderer.__about__ import TEMPLATE_GPKG, TEMPLATE_SHP_V2, TEMPLATE_SHP_V3
from bd_topo_renderer.toolbelt.log_handler import PlgLogger


# ############################################################################
# ########## Enums #################
# ##################################


class SourceFormat(Enum):
    """Enumeration of supported BD TOPO® source formats.

    Attributes:
        GPKG: Single GeoPackage file (``.gpkg``).
        SHP: Root folder of the IGN SHP folder tree (v2 or v3,
            auto-detected).
    """

    GPKG = "gpkg"
    SHP = "shp"


class ShpVersion(Enum):
    """Enumeration of detected BD TOPO® SHP folder tree versions.

    Attributes:
        V3: BD TOPO® v3.x folder layout (``TRANSPORT/``, ``BATI/``, etc.).
        V2: BD TOPO® v2.x folder layout (``A_RESEAU_ROUTIER/``,
            ``E_BATI/``, etc.).
        UNKNOWN: Folder structure not recognised as either v2 or v3.
    """

    V3 = "v3"
    V2 = "v2"
    UNKNOWN = "unknown"


# ############################################################################
# ########## Classes ###############
# ##################################


class BdTopoProjectGenerator:
    """Generate a QGIS project from a BD TOPO® template.

    Instantiate once per generation operation, call :meth:`generate`, then
    discard. The instance is not designed to be reused across multiple
    generation calls.

    Args:
        source_format (SourceFormat): Whether the user is supplying a
            GeoPackage file or an SHP root folder.
        source_path (Path): Absolute path to the GeoPackage file (GPKG) or
            to the root directory of the SHP folder tree (SHP).

    Attributes:
        source_format (SourceFormat): Source format supplied at construction.
        source_path (Path): Resolved absolute path supplied at construction.
        log (callable): Shortcut to :meth:`PlgLogger.log`.

    Examples:
        >>> from pathlib import Path
        >>> from bd_topo_renderer.process import BdTopoProjectGenerator, SourceFormat
        >>> gen = BdTopoProjectGenerator(
        ...     source_format=SourceFormat.GPKG,
        ...     source_path=Path("/data/BDT_3-5.gpkg"),
        ... )
        >>> success, message = gen.generate()
    """

    # Folder name whose presence identifies a BD TOPO® v3.x SHP tree.
    _SHP_V3_SIGNATURE: str = "TRANSPORT"

    # Folder name whose presence identifies a BD TOPO® v2.x SHP tree.
    _SHP_V2_SIGNATURE: str = "A_RESEAU_ROUTIER"

    # Regex matching a <datasource> element in a QGS XML file.
    # Group 1 = opening tag, group 2 = content, group 3 = closing tag.
    _RE_DATASOURCE = re.compile(
        r"(<datasource>)(.*?)(</datasource>)", re.DOTALL
    )

    # Regex matching a source="..." attribute in a layer-tree-layer element.
    # Group 1 = quote+prefix, group 2 = value, group 3 = closing quote.
    _RE_SOURCE_ATTR = re.compile(
        r'(source=")([^"]*?)(")'
    )

    def __init__(self, source_format: SourceFormat, source_path: Path) -> None:
        self.source_format = source_format
        self.source_path = source_path.resolve()
        self.log = PlgLogger.log

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self, save_path: Path) -> tuple[bool, str]:
        """Run the full generation pipeline and load the project into QGIS.

        The pipeline consists of three steps:

        1. Read the bundled QGS template for the selected format
           (auto-detecting SHP version when applicable).
        2. Substitute all data source references with the user-supplied path.
        3. Write the result directly to ``save_path`` and open it in QGIS via
           :class:`qgis.core.QgsProject`, so that the QGIS title bar reflects
           the correct project name from the start.

        Args:
            save_path (Path): Absolute path where the generated project will
                be written (``.qgz`` or ``.qgs``).

        Returns:
            tuple[bool, str]: A ``(success, message)`` pair where ``success``
                is ``True`` when the project was loaded without errors, and
                ``message`` provides a human-readable status description.
        """
        # 1. Select and read template
        template_path_result = self._get_template_path()
        if isinstance(template_path_result, tuple):
            # Error: auto-detection failed
            return False, template_path_result[1]

        template_path = template_path_result
        self.log(
            message=f"Reading template: {template_path}",
            log_level=Qgis.MessageLevel.Info,
        )

        try:
            xml_content = template_path.read_text(encoding="utf-8")
        except OSError as err:
            msg = f"Cannot read template file: {err}"
            self.log(message=msg, log_level=Qgis.MessageLevel.Critical, push=True)
            return False, msg

        # 2. Substitute paths
        try:
            xml_content = self._substitute_paths(xml_content)
        except Exception as err:
            msg = f"Path substitution failed: {err}"
            self.log(message=msg, log_level=Qgis.MessageLevel.Critical, push=True)
            return False, msg

        # 3. Write directly to save_path and load in QGIS
        try:
            success, message = self._load_project(xml_content, save_path)
        except Exception as err:
            msg = f"Project loading failed: {err}"
            self.log(message=msg, log_level=Qgis.MessageLevel.Critical, push=True)
            return False, msg

        return success, message

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _detect_shp_version(self) -> ShpVersion:
        """Detect the BD TOPO® SHP version from the folder structure.

        Inspects the immediate sub-directories of :attr:`source_path` for
        the presence of known signature folders:

        - ``TRANSPORT`` → BD TOPO® v3.x
        - ``A_RESEAU_ROUTIER`` → BD TOPO® v2.x

        The check is case-insensitive to handle potential casing differences
        across file systems.

        Returns:
            ShpVersion: The detected version, or ``ShpVersion.UNKNOWN`` when
                neither signature folder is found.
        """
        subdirs = {p.name.upper() for p in self.source_path.iterdir() if p.is_dir()}

        if self._SHP_V3_SIGNATURE.upper() in subdirs:
            self.log(
                message="SHP folder tree detected as BD TOPO® v3.x.",
                log_level=Qgis.MessageLevel.Info,
            )
            return ShpVersion.V3

        if self._SHP_V2_SIGNATURE.upper() in subdirs:
            self.log(
                message="SHP folder tree detected as BD TOPO® v2.x.",
                log_level=Qgis.MessageLevel.Info,
            )
            return ShpVersion.V2

        self.log(
            message=(
                f"SHP version not recognised in: {self.source_path}. "
                f"Expected '{self._SHP_V3_SIGNATURE}' (v3) or "
                f"'{self._SHP_V2_SIGNATURE}' (v2) subfolder."
            ),
            log_level=Qgis.MessageLevel.Warning,
        )
        return ShpVersion.UNKNOWN

    def _get_template_path(self) -> Path | tuple[bool, str]:
        """Return the path to the bundled QGS template for the current format.

        For ``SourceFormat.SHP``, auto-detects the BD TOPO® version by
        calling :meth:`_detect_shp_version` and returns the matching template.

        Returns:
            Path: Absolute path to the template file on success.
            tuple[bool, str]: ``(False, error_message)`` when SHP version
                detection fails.
        """
        if self.source_format == SourceFormat.GPKG:
            return TEMPLATE_GPKG

        shp_version = self._detect_shp_version()

        if shp_version == ShpVersion.V3:
            return TEMPLATE_SHP_V3
        elif shp_version == ShpVersion.V2:
            return TEMPLATE_SHP_V2
        else:
            msg = (
                "The selected folder does not appear to be a BD TOPO® SHP "
                "root directory. Expected a subfolder named "
                f"'{self._SHP_V3_SIGNATURE}' (v3.x) or "
                f"'{self._SHP_V2_SIGNATURE}' (v2.x)."
            )
            return False, msg

    def _substitute_paths(self, xml_content: str) -> str:
        """Replace all data source paths in the template XML.

        Delegates to the format-specific substitution method.

        Args:
            xml_content (str): Raw XML content of the QGS template.

        Returns:
            str: XML content with updated data source paths.
        """
        if self.source_format == SourceFormat.GPKG:
            return self._substitute_gpkg_paths(xml_content)
        return self._substitute_shp_paths(xml_content)

    def _substitute_gpkg_paths(self, xml_content: str) -> str:
        """Replace GeoPackage file paths in the template XML.

        The template contains paths of the form::

            ./data_source/.../BDT_3-5_GPKG_...gpkg
            ./data_source/.../BDT_3-5_GPKG_...gpkg|layername=xxx
            ./data_source/.../BDT_3-5_GPKG_...gpkg|layername=xxx|subset=...

        All occurrences — whether inside ``<datasource>`` tags or ``source=``
        attributes — have their file path part replaced with the absolute path
        supplied by the user. The ``|layername=`` and ``|subset=`` qualifiers
        are preserved unchanged.

        Args:
            xml_content (str): Raw XML content of the GPKG QGS template.

        Returns:
            str: XML with all GPKG paths pointing to the user-supplied file.
        """
        gpkg_str = self.source_path.as_posix()

        def replace_gpkg(match_value: str) -> str:
            """Replace the file path part of a datasource string.

            Args:
                match_value (str): The raw datasource value, e.g.
                    ``./data_source/xxx.gpkg|layername=commune``.

            Returns:
                str: Datasource value with updated file path.
            """
            parts = match_value.split("|", 1)
            qualifier = f"|{parts[1]}" if len(parts) > 1 else ""
            return f"{gpkg_str}{qualifier}"

        def sub_datasource(m: re.Match) -> str:
            return m.group(1) + replace_gpkg(m.group(2)) + m.group(3)

        xml_content = self._RE_DATASOURCE.sub(sub_datasource, xml_content)

        def sub_source_attr(m: re.Match) -> str:
            return m.group(1) + replace_gpkg(m.group(2)) + m.group(3)

        xml_content = self._RE_SOURCE_ATTR.sub(sub_source_attr, xml_content)

        return xml_content

    def _substitute_shp_paths(self, xml_content: str) -> str:
        """Replace SHP root directory paths in the template XML.

        The template contains relative paths of the form::

            ./THEME/LAYER_NAME.SHP
            ./THEME/LAYER_NAME.SHP|subset=...

        All non-empty occurrences have their leading ``./`` replaced with
        the absolute path of the user-supplied root directory. Theme
        sub-folders, file names and QGIS qualifiers are preserved. Empty
        datasources (sources vides) are left untouched.

        After path substitution, :meth:`_normalize_shp_extensions` is called
        to ensure that ``.shp`` and ``.dbf`` extensions in the final paths
        match the actual case on disk, making the result work regardless of
        whether the source files use upper- or lower-case extensions.

        Args:
            xml_content (str): Raw XML content of the SHP QGS template
                (v2 or v3).

        Returns:
            str: XML with all SHP paths rooted at the user-supplied folder
                and file extensions normalised to match disk casing.
        """
        root_str = self.source_path.as_posix()

        def replace_shp(match_value: str) -> str:
            """Replace the leading ``./`` with the absolute root path.

            Empty strings (sources vides) are returned unchanged.

            Args:
                match_value (str): The raw datasource value, e.g.
                    ``./E_BATI/BATIMENT.SHP``.

            Returns:
                str: Datasource value rooted at the user-supplied directory,
                    or empty string if the input is empty.
            """
            if not match_value:
                return match_value
            if match_value.startswith("./"):
                return f"{root_str}/{match_value[2:]}"
            return match_value

        def sub_datasource(m: re.Match) -> str:
            return m.group(1) + replace_shp(m.group(2)) + m.group(3)

        xml_content = self._RE_DATASOURCE.sub(sub_datasource, xml_content)

        def sub_source_attr(m: re.Match) -> str:
            return m.group(1) + replace_shp(m.group(2)) + m.group(3)

        xml_content = self._RE_SOURCE_ATTR.sub(sub_source_attr, xml_content)

        xml_content = self._normalize_shp_extensions(xml_content)

        return xml_content

    def _normalize_shp_extensions(self, xml_content: str) -> str:
        """Normalise ``.shp`` and ``.dbf`` extensions to match actual disk casing.

        QGIS is case-sensitive regarding file extensions on Linux. The
        template may contain ``.SHP`` while the data files use ``.shp``, or
        vice-versa. This method resolves each path that appears in a
        ``<datasource>`` or ``source=`` context against the file system and
        replaces the extension with whichever casing actually exists on disk.

        If neither ``.shp`` nor ``.SHP`` (resp. ``.dbf`` / ``.DBF``) is found
        for a given path, the original casing from the template is preserved
        and a warning is logged.

        Only absolute paths (i.e. paths that start with the resolved
        :attr:`source_path`) are processed. Empty datasources and GPKG paths
        are ignored.

        Args:
            xml_content (str): XML content after path substitution.

        Returns:
            str: XML content with file extensions normalised to disk casing.
        """
        _EXT_PAIRS = [(".SHP", ".shp"), (".DBF", ".dbf")]

        def resolve_ext(path_str: str) -> str:
            """Return *path_str* with its file extension corrected to disk casing.

            Splits off any QGIS qualifiers (``|layername=``, ``|subset=``,
            etc.) before probing the file system, then reattaches them.

            Args:
                path_str (str): Raw datasource value, e.g.
                    ``/data/BDT/TRANSPORT/ROUTE.SHP``.

            Returns:
                str: Same path with extension corrected, or the original
                    string if the file is not found in either casing.
            """
            if not path_str or not path_str.startswith(self.source_path.as_posix()):
                return path_str

            # Split qualifiers
            parts = path_str.split("|", 1)
            file_part = parts[0]
            qualifier = f"|{parts[1]}" if len(parts) > 1 else ""

            for upper_ext, lower_ext in _EXT_PAIRS:
                for try_ext in (upper_ext, lower_ext):
                    if file_part.upper().endswith(upper_ext):
                        # Try both casings on disk
                        stem = file_part[: -len(try_ext)]
                        for ext in (upper_ext, lower_ext):
                            candidate = Path(stem + ext)
                            if candidate.exists():
                                return candidate.as_posix() + qualifier

                        self.log(
                            message=(
                                f"SHP file not found in either casing: {file_part}"
                            ),
                            log_level=Qgis.MessageLevel.Warning,
                        )
                        return path_str  # preserve original

            return path_str

        def sub_datasource(m: re.Match) -> str:
            return m.group(1) + resolve_ext(m.group(2)) + m.group(3)

        xml_content = self._RE_DATASOURCE.sub(sub_datasource, xml_content)

        def sub_source_attr(m: re.Match) -> str:
            return m.group(1) + resolve_ext(m.group(2)) + m.group(3)

        xml_content = self._RE_SOURCE_ATTR.sub(sub_source_attr, xml_content)

        return xml_content

    def _load_project(self, xml_content: str, save_path: Path) -> tuple[bool, str]:
        """Write the substituted XML to the final save path and open it in QGIS.

        The project is saved as a ``.qgz`` file (a zip archive containing the
        ``.qgs`` XML). Writing directly to ``save_path`` ensures that QGIS
        registers the correct filename from the start, so the title bar
        displays the project name rather than a temporary path.

        Args:
            xml_content (str): Fully substituted QGS XML content.
            save_path (Path): Absolute path where the project file is written.
                Must have a ``.qgz`` extension.

        Returns:
            tuple[bool, str]: ``(True, success_message)`` on success,
                ``(False, error_message)`` on failure.
        """
        import zipfile

        # The inner .qgs filename inside the zip matches the outer .qgz name
        inner_name = save_path.with_suffix(".qgs").name

        try:
            with zipfile.ZipFile(save_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(inner_name, xml_content.encode("utf-8"))
        except OSError as err:
            msg = f"Cannot write project file to {save_path}: {err}"
            self.log(message=msg, log_level=Qgis.MessageLevel.Critical, push=True)
            return False, msg

        self.log(
            message=f"Loading project from: {save_path}",
            log_level=Qgis.MessageLevel.Info,
        )

        project = QgsProject.instance()
        ok = project.read(str(save_path))

        if ok:
            self._center_on_communes()
            msg = "BD Topo Render: project loaded successfully."
            self.log(
                message=msg,
                log_level=Qgis.MessageLevel.Success,
                push=True,
            )
            return True, msg
        else:
            msg = "BD Topo Render: QGIS failed to read the generated project."
            self.log(
                message=msg,
                log_level=Qgis.MessageLevel.Critical,
                push=True,
            )
            return False, msg

    def _center_on_communes(self) -> None:
        """Center the map canvas on the centroid of the COMMUNE layer extent at 1:25 000.

        Searches all loaded layers for a layer whose name matches ``COMMUNE``
        (case-insensitive). When found, computes the bounding box of all
        features, derives its centroid, and pans the map canvas to that point
        at a scale of 1:25 000.

        If no COMMUNE layer is found, or if the layer has no features, the
        canvas is left unchanged and a warning is logged.

        The centroid is computed from the layer's spatial extent
        (``QgsVectorLayer.extent()``), which is fast and does not require
        iterating over features.
        """
        if iface is None:
            self.log(
                message="No QGIS interface available — skipping canvas centering.",
                log_level=Qgis.MessageLevel.Warning,
            )
            return

        commune_layer = None
        for layer in QgsProject.instance().mapLayers().values():
            if layer.name().upper() == "COMMUNE":
                commune_layer = layer
                break

        if commune_layer is None:
            self.log(
                message="COMMUNE layer not found — canvas centering skipped.",
                log_level=Qgis.MessageLevel.Warning,
            )
            return

        extent = commune_layer.extent()
        if extent.isEmpty():
            self.log(
                message="COMMUNE layer extent is empty — canvas centering skipped.",
                log_level=Qgis.MessageLevel.Warning,
            )
            return

        centroid = extent.center()
        canvas = iface.mapCanvas()
        canvas.zoomScale(25000)
        canvas.setCenter(centroid)
        canvas.refresh()

        self.log(
            message=(
                f"Canvas centered on COMMUNE centroid "
                f"({centroid.x():.2f}, {centroid.y():.2f}) at 1:25 000."
            ),
            log_level=Qgis.MessageLevel.Info,
        )
        self._sync_layout_map(canvas)

    def _sync_layout_map(self, canvas) -> None:
        """Synchronise the layout map item extent with the current canvas extent.

        Looks up the print layout named ``"Export_2500"`` in the current
        project and sets the extent of its map item ``"Carte 1"`` to match
        the current map canvas extent, using
        :meth:`qgis.core.QgsLayoutItemMap.zoomToExtent`.

        This ensures that the print layout reflects the view centered on the
        COMMUNE layer centroid at 1:25 000.

        If the layout or the map item is not found, a warning is logged and
        the method returns silently without raising an exception.

        Args:
            canvas: The QGIS map canvas instance, as returned by
                ``iface.mapCanvas()``. Its current extent is used to update
                the layout map item.
        """
        layout = QgsProject.instance().layoutManager().layoutByName("Export_25000")
        if layout is None:
            self.log(
                message="Layout 'Export_25000' not found — layout map sync skipped.",
                log_level=Qgis.MessageLevel.Warning,
            )
            return

        map_item = layout.itemById("Carte 1")
        if map_item is None:
            self.log(
                message="Map item 'Carte 1' not found in layout 'Export_25000' — sync skipped.",
                log_level=Qgis.MessageLevel.Warning,
            )
            return

        map_item.zoomToExtent(canvas.extent())

        self.log(
            message="Layout 'Export_25000' / 'Carte 1' extent synchronised with canvas.",
            log_level=Qgis.MessageLevel.Info,
        )
