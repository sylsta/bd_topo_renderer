#! python3  # noqa: E265

"""
QGIS plugin entry point.

This module is loaded by QGIS when the plugin is enabled.
It must expose a ``classFactory`` function that returns the plugin instance.
"""

# project
from bd_topo_renderer.bd_topo_renderer import BdTopoRenderPlugin


def classFactory(iface):
    """Instantiate the plugin when QGIS loads it.

    This is the mandatory entry point called by QGIS plugin loader.

    Args:
        iface (QgisInterface): A QGIS interface instance providing hooks
            to manipulate the QGIS application at runtime.

    Returns:
        BdTopoRenderPlugin: the plugin instance.
    """
    return BdTopoRenderPlugin(iface)
