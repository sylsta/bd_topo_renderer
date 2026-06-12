# Usage

## Before you start

BD Topo Render **requires an empty QGIS project**. If your current project contains layers, create a new project first (**Project → New**) before launching the plugin.

If the project is not empty, the plugin displays a warning and does nothing.

## Launching the plugin

Go to **Plugins → BD Topo Render → Generate BD TOPO® project…**

## Step 1 — Choose the source format

Select the format that matches your BD TOPO® data:

| Option | When to use |
|---|---|
| **GeoPackage (.gpkg)** | You downloaded BD TOPO® as a single `.gpkg` file |
| **SHP folder tree** | You downloaded BD TOPO® as a folder of shapefiles |

For the SHP format, the version (v2.x or v3.x) is **detected automatically** from the folder structure. No manual selection is required.

## Step 2 — Select the data source

Click **Browse…** and navigate to:

- **GeoPackage**: the `.gpkg` file (e.g. `BDT_3-5_GPKG_LAMB93_D030-ED2026-03-15.gpkg`).
- **SHP**: the **root folder** that directly contains the theme sub-folders.
  - v3.x: the folder containing `TRANSPORT/`, `BATI/`, `HYDROGRAPHIE/`, etc.
  - v2.x: the folder containing `A_RESEAU_ROUTIER/`, `E_BATI/`, `D_HYDROGRAPHIE/`, etc.

The plugin remembers the last used path between sessions.

## Step 3 — Choose a save location

Click **OK**. Before generating the project, a save dialog opens. Choose a location and a name for the `.qgz` project file.

If you cancel the save dialog, no project is generated.

## Step 4 — Generation

The plugin then:

1. Selects the appropriate QGS template (GPKG, SHP v2 or SHP v3).
2. Replaces all data source paths in the template with the path you supplied.
3. Saves the project as a `.qgz` file at the chosen location.
4. Loads the project into QGIS.
5. Centers the map canvas on the centroid of the **COMMUNE** layer extent at **1:25 000**.
6. Synchronises the **Export_25000** print layout map item with the canvas extent.

A success notification appears in the QGIS message bar.

## Settings

Go to **Plugins → BD Topo Render → Settings** (or **Settings → Options → BD Topo Render**):

- **Debug mode**: enables verbose logging in the QGIS message log panel. Useful when reporting a bug.

## Troubleshooting

| Problem | Solution |
|---|---|
| *"The current QGIS project is not empty"* | Create a new empty project (**Project → New**) before running the plugin |
| *"Path not found"* | Check that the file or folder still exists at the selected path |
| *"QGIS failed to read the generated project"* | Check that the BD TOPO® data is version 2.x or 3.x and that the folder structure is correct |
| SHP version not detected | Make sure you selected the correct root folder (the one containing the theme sub-folders, not a sub-folder itself) |
| Layers appear but show no data | Verify that the file names inside the SHP folder match the expected names (case may differ) |

[Back to index](index.md)
