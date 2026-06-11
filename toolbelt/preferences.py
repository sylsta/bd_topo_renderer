#! python3  # noqa: E265

"""
Plugin settings management.

Defines the settings data structure and provides read/write helpers
built on top of ``QgsSettings`` (persisted in the QGIS user profile).
"""

# standard library
from dataclasses import asdict, dataclass, fields

# PyQGIS — imported via qgis.PyQt for Qt5/Qt6 compatibility
from qgis.core import Qgis, QgsSettings

# project
from bd_topo_renderer.__about__ import __title__, __version__

# ############################################################################
# ########## Classes ###############
# ##################################


@dataclass
class PlgSettingsStructure:
    """Plugin settings structure with default values.

    Each field maps to a key stored under the plugin's ``QgsSettings`` group.
    Default values are used when no saved value is found.

    Attributes:
        debug_mode (bool): Enable verbose logging to the QGIS message panel.
            Defaults to ``False``.
        version (str): Last saved plugin version. Used to detect upgrades.
            Defaults to the current plugin version from ``__about__``.
        last_source_format (str): Last format selected by the user
            (``"gpkg"`` or ``"shp"``). Defaults to ``"gpkg"``.
        last_gpkg_path (str): Absolute path to the last GeoPackage file
            selected by the user. Defaults to empty string.
        last_shp_dir (str): Absolute path to the last SHP root folder
            selected by the user. Defaults to empty string.
        last_save_dir (str): Absolute path to the last directory used
            when saving a generated project (``.qgz``).
            Defaults to empty string (falls back to home directory).
    """

    # global
    debug_mode: bool = False
    version: str = __version__

    # last used paths / format (restored on next plugin open)
    last_source_format: str = "gpkg"
    last_gpkg_path: str = ""
    last_shp_dir: str = ""
    last_save_dir: str = ""


class PlgOptionsManager:
    """Read and write plugin settings from/to ``QgsSettings``.

    All operations are grouped under the plugin title key to avoid
    collisions with other plugins or QGIS core settings.
    """

    @staticmethod
    def get_plg_settings() -> PlgSettingsStructure:
        """Load plugin settings from ``QgsSettings`` and return as a dataclass.

        Returns:
            PlgSettingsStructure: dataclass instance populated with values
                from ``QgsSettings``, falling back to defaults where no
                saved value exists.
        """
        settings_fields = fields(PlgSettingsStructure)

        settings = QgsSettings()
        settings.beginGroup(__title__)

        li_settings_values = []
        for field in settings_fields:
            try:
                value = settings.value(
                    key=field.name, defaultValue=field.default, type=field.type
                )
                li_settings_values.append(value)
            except TypeError:
                li_settings_values.append(
                    settings.value(key=field.name, defaultValue=field.default)
                )

        settings.endGroup()

        return PlgSettingsStructure(*li_settings_values)

    @staticmethod
    def get_value_from_key(key: str, default=None, exp_type=None):
        """Read a single setting value by key.

        Args:
            key (str): Setting key. Must be an attribute of
                ``PlgSettingsStructure``.
            default: Value returned when the key is not found.
                Defaults to ``None``.
            exp_type: Expected Python type for ``QgsSettings.value()``
                type coercion. Defaults to ``None`` (no coercion).

        Returns:
            The setting value, or ``None`` if the key is invalid or
            an error occurs.
        """
        import bd_topo_renderer.toolbelt.log_handler as log_hdlr

        if not hasattr(PlgSettingsStructure, key):
            log_hdlr.PlgLogger.log(
                message="Bad settings key. Must be one of: {}".format(
                    ", ".join(f.name for f in fields(PlgSettingsStructure))
                ),
                log_level=Qgis.MessageLevel.Warning,
            )
            return None

        settings = QgsSettings()
        settings.beginGroup(__title__)

        try:
            out_value = settings.value(key=key, defaultValue=default, type=exp_type)
        except Exception as err:
            import bd_topo_renderer.toolbelt.log_handler as log_hdlr  # noqa: F811
            log_hdlr.PlgLogger.log(
                message="Error reading setting '{}': {}".format(key, err)
            )
            out_value = None

        settings.endGroup()
        return out_value

    @classmethod
    def set_value_from_key(cls, key: str, value) -> bool:
        """Write a single setting value by key.

        Args:
            key (str): Setting key. Must be an attribute of
                ``PlgSettingsStructure``.
            value: Value to persist.

        Returns:
            bool: ``True`` if the value was saved, ``False`` otherwise.
        """
        import bd_topo_renderer.toolbelt.log_handler as log_hdlr

        if not hasattr(PlgSettingsStructure, key):
            log_hdlr.PlgLogger.log(
                message="Bad settings key. Must be one of: {}".format(
                    ", ".join(f.name for f in fields(PlgSettingsStructure))
                ),
                log_level=Qgis.MessageLevel.Critical,
            )
            return False

        settings = QgsSettings()
        settings.beginGroup(__title__)

        try:
            settings.setValue(key, value)
            out_value = True
        except Exception as err:
            log_hdlr.PlgLogger.log(
                message="Error writing setting '{}': {}".format(key, err)
            )
            out_value = False

        settings.endGroup()
        return out_value

    @classmethod
    def save_from_object(cls, plugin_settings_obj: PlgSettingsStructure) -> None:
        """Persist all settings from a ``PlgSettingsStructure`` instance.

        Args:
            plugin_settings_obj (PlgSettingsStructure): Settings dataclass
                instance whose values will be written to ``QgsSettings``.
        """
        settings = QgsSettings()
        settings.beginGroup(__title__)

        for k, v in asdict(plugin_settings_obj).items():
            cls.set_value_from_key(k, v)

        settings.endGroup()
