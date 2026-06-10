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
  IGN BD TOPO® SHP folder tree (e.g. the folder that contains
  ``ADMINISTRATIF/``, ``BATI/``, etc.). Every ``<datasource>`` entry is
  replaced so that the root path points to the supplied folder while retaining
  the theme sub-folder and file name.

The substitution operates directly on the XML text of the template file so
that all layer styles, rendering rules and scale-based visibility settings
defined in the template are preserved without modification.
"""

# standard library
import re
import tempfile
from enum import Enum
from pathlib import Path
from typing import Optional

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import Qgs, QgsProject

# project
from bd_topo_render.__about__ import TEMPLATE_GPKG, TEMPLATE_SHP
from bd_topo_render.toolbelt.log_handler import PlgLogger


# ############################################################################
# ########## Enums #################
# ##################################


class SourceFormat(Enum):
    """Enumeration of supported BD TOPO® source formats.

    Attributes:
        GPKG: Single GeoPackage file (``.gpkg``).
        SHP: Root folder of the IGN SHP folder tree.
    """

    GPKG = "gpkg"
    SHP = "shp"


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
        >>> from bd_topo_render.logic import BdTopoProjectGenerator, SourceFormat
        >>> gen = BdTopoProjectGenerator(
        ...     source_format=SourceFormat.GPKG,
        ...     source_path=Path("/data/BDT_3-5.gpkg"),
        ... )
        >>> success, message = gen.generate()
    """

    # Regex matching a <datasource> element in a QGS XML file.
    # Group 1 captures everything between the tags.
    _RE_DATASOURCE = re.compile(
        r"(<datasource>)(.*?)(</datasource>)", re.DOTALL
    )

    # Regex matching a source="..." attribute in a layer-tree-layer element.
    # Group 1 captures the attribute value.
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

    def generate(self) -> tuple[bool, str]:
        """Run the full generation pipeline and load the project into QGIS.

        The pipeline consists of three steps:

        1. Read the bundled QGS template for the selected format.
        2. Substitute all data source references with the user-supplied path.
        3. Write the result to a temporary file and open it in QGIS via
           :class:`qgis.core.QgsProject`.

        Returns:
            tuple[bool, str]: A ``(success, message)`` pair where ``success``
                is ``True`` when the project was loaded without errors, and
                ``message`` provides a human-readable status description.
        """
        # 1. Select and read template
        template_path = self._get_template_path()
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

        # 3. Write to temp file and load in QGIS
        try:
            success, message = self._load_project(xml_content)
        except Exception as err:
            msg = f"Project loading failed: {err}"
            self.log(message=msg, log_level=Qgis.MessageLevel.Critical, push=True)
            return False, msg

        return success, message

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_template_path(self) -> Path:
        """Return the path to the bundled QGS template for the current format.

        Returns:
            Path: Absolute path to the template file inside the plugin's
                ``resources/templates/`` directory.
        """
        if self.source_format == SourceFormat.GPKG:
            return TEMPLATE_GPKG
        return TEMPLATE_SHP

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
            # Split on the first pipe character to isolate file path
            # from QGIS-specific qualifiers (layername, subset, etc.)
            parts = match_value.split("|", 1)
            qualifier = f"|{parts[1]}" if len(parts) > 1 else ""
            return f"{gpkg_str}{qualifier}"

        # Replace inside <datasource>...</datasource>
        def sub_datasource(m: re.Match) -> str:
            return m.group(1) + replace_gpkg(m.group(2)) + m.group(3)

        xml_content = self._RE_DATASOURCE.sub(sub_datasource, xml_content)

        # Replace inside source="..." attributes (layer-tree-layer)
        def sub_source_attr(m: re.Match) -> str:
            return m.group(1) + replace_gpkg(m.group(2)) + m.group(3)

        xml_content = self._RE_SOURCE_ATTR.sub(sub_source_attr, xml_content)

        return xml_content

    def _substitute_shp_paths(self, xml_content: str) -> str:
        """Replace SHP root directory paths in the template XML.

        The template contains relative paths of the form::

            ./THEME/LAYER_NAME.shp
            ./THEME/LAYER_NAME.shp|subset=...
            ./THEME/LAYER_NAME.dbf|layername=LAYER_NAME

        All occurrences have their leading ``./`` replaced with the absolute
        path of the user-supplied root directory. Theme sub-folders, file
        names and QGIS qualifiers are preserved unchanged.

        Args:
            xml_content (str): Raw XML content of the SHP QGS template.

        Returns:
            str: XML with all SHP paths rooted at the user-supplied folder.
        """
        root_str = self.source_path.as_posix()

        def replace_shp(match_value: str) -> str:
            """Replace the leading ``./`` with the absolute root path.

            Args:
                match_value (str): The raw datasource value, e.g.
                    ``./BATI/BATIMENT.shp``.

            Returns:
                str: Datasource value rooted at the user-supplied directory.
            """
            if match_value.startswith("./"):
                return f"{root_str}/{match_value[2:]}"
            return match_value

        # Replace inside <datasource>...</datasource>
        def sub_datasource(m: re.Match) -> str:
            return m.group(1) + replace_shp(m.group(2)) + m.group(3)

        xml_content = self._RE_DATASOURCE.sub(sub_datasource, xml_content)

        # Replace inside source="..." attributes (layer-tree-layer)
        def sub_source_attr(m: re.Match) -> str:
            return m.group(1) + replace_shp(m.group(2)) + m.group(3)

        xml_content = self._RE_SOURCE_ATTR.sub(sub_source_attr, xml_content)

        return xml_content

    def _load_project(self, xml_content: str) -> tuple[bool, str]:
        """Write the substituted XML to a temporary file and open it in QGIS.

        The temporary file is written to the system temp directory with a
        ``.qgs`` suffix. QGIS retains a reference to the loaded project;
        the temp file is only needed during the load operation.

        Args:
            xml_content (str): Fully substituted QGS XML content.

        Returns:
            tuple[bool, str]: ``(True, success_message)`` on success,
                ``(False, error_message)`` on failure.
        """
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".qgs",
            delete=False,
        ) as tmp:
            tmp.write(xml_content)
            tmp_path = tmp.name

        self.log(
            message=f"Loading project from temporary file: {tmp_path}",
            log_level=Qgis.MessageLevel.Info,
        )

        project = QgsProject.instance()
        ok = project.read(tmp_path)

        # Clean up temp file regardless of outcome
        try:
            Path(tmp_path).unlink()
        except OSError:
            pass

        if ok:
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
