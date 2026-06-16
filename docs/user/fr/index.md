# BD Topo Render

**BD Topo Render** génère un projet QGIS de carte topographique prêt à l'emploi à partir des données IGN BD TOPO®.

Le style de rendu est basé sur le [projet carte topo de Florian Boret](https://github.com/igeofr/qgis3), adapté pour une utilisation directe avec les données ouvertes de l'IGN.

## Formats supportés

| Format | Description |
|---|---|
| **GeoPackage** | Un fichier `.gpkg` unique contenant toutes les couches BD TOPO® |
| **SHP v3.x** | Arborescence avec les thèmes `TRANSPORT/`, `BATI/`, etc. (BD TOPO® 3.x) |
| **SHP v2.x** | Arborescence avec les thèmes `A_RESEAU_ROUTIER/`, `E_BATI/`, etc. (BD TOPO® 2.x) |

La version du format SHP est **détectée automatiquement** à partir de la structure des dossiers.

## Prérequis

- QGIS 3.40 ou ultérieur (compatible avec QGIS 4.x)
- Données IGN BD TOPO® (version 2.x ou 3.x), disponibles gratuitement sur [cartes.gouv.fr](https://cartes.gouv.fr/rechercher-une-donnee/dataset/IGNF_BD-TOPO)
- Un projet QGIS **vide** avant de lancer le plugin

## Sommaire

- [Installation](installation.md)
- [Utilisation](usage.md)
