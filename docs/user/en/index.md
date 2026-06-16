# BD Topo Render

**BD Topo Render** generates a ready-to-use QGIS topographic map project from IGN BD TOPO® data.

The rendering style is based on [Florian Boret's carte topo project](https://github.com/igeofr/qgis3), adapted for direct use with IGN open data.

## Supported formats

| Format | Description |
|---|---|
| **GeoPackage** | A single `.gpkg` file containing all BD TOPO® layers |
| **SHP v3.x** | Folder tree with themes `TRANSPORT/`, `BATI/`, etc. (BD TOPO® 3.x) |
| **SHP v2.x** | Folder tree with themes `A_RESEAU_ROUTIER/`, `E_BATI/`, etc. (BD TOPO® 2.x) |

The SHP format version is **detected automatically** from the folder structure.

## Requirements

- QGIS 3.40 or later (compatible with QGIS 4.x)
- IGN BD TOPO® data (version 2.x or 3.x), available free of charge from [cartes.gouv.fr](https://cartes.gouv.fr/rechercher-une-donnee/dataset/IGNF_BD-TOPO)
- An **empty** QGIS project before running the plugin

## Contents

- [Installation](installation.md)
- [Usage](usage.md)
