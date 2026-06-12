# Utilisation

## Avant de commencer

BD Topo Render **nécessite un projet QGIS vide**. Si votre projet courant contient des couches, créez un nouveau projet (**Projet → Nouveau**) avant de lancer le plugin.

Si le projet n'est pas vide, le plugin affiche un avertissement et s'arrête.

## Lancer le plugin

Allez dans **Extensions → BD Topo Render → Générer un projet BD TOPO®…**

## Étape 1 — Choisir le format source

Sélectionnez le format correspondant à vos données BD TOPO® :

| Option | Quand l'utiliser |
|---|---|
| **GeoPackage (.gpkg)** | Vous avez téléchargé la BD TOPO® sous forme d'un fichier `.gpkg` unique |
| **Arborescence SHP** | Vous avez téléchargé la BD TOPO® sous forme d'un dossier de shapefiles |

Pour le format SHP, la version (v2.x ou v3.x) est **détectée automatiquement** à partir de la structure des dossiers. Aucune sélection manuelle n'est nécessaire.

## Étape 2 — Sélectionner la source de données

Cliquez sur **Parcourir…** et naviguez vers :

- **GeoPackage** : le fichier `.gpkg` (ex. `BDT_3-5_GPKG_LAMB93_D030-ED2026-03-15.gpkg`).
- **SHP** : le **dossier racine** contenant directement les sous-dossiers thématiques.
  - v3.x : le dossier contenant `TRANSPORT/`, `BATI/`, `HYDROGRAPHIE/`, etc.
  - v2.x : le dossier contenant `A_RESEAU_ROUTIER/`, `E_BATI/`, `D_HYDROGRAPHIE/`, etc.

Le plugin mémorise le dernier chemin utilisé entre les sessions.

## Étape 3 — Choisir l'emplacement de sauvegarde

Cliquez sur **OK**. Avant la génération, une fenêtre de sauvegarde s'ouvre. Choisissez un emplacement et un nom pour le fichier de projet `.qgz`.

Si vous annulez la fenêtre de sauvegarde, aucun projet n'est généré.

## Étape 4 — Génération

Le plugin effectue alors les opérations suivantes :

1. Sélectionne le template QGS approprié (GPKG, SHP v2 ou SHP v3).
2. Remplace tous les chemins de sources de données dans le template par le chemin fourni.
3. Sauvegarde le projet au format `.qgz` à l'emplacement choisi.
4. Charge le projet dans QGIS.
5. Centre la vue sur le centroïde de l'emprise de la couche **COMMUNE** à l'échelle **1:25 000**.
6. Synchronise l'objet map du gabarit d'impression **Export_25000** avec l'emprise de la vue.

Une notification de succès apparaît dans la barre de messages QGIS.

## Paramètres

Allez dans **Extensions → BD Topo Render → Paramètres** (ou **Préférences → Options → BD Topo Render**) :

- **Mode débogage** : active la journalisation détaillée dans le panneau des messages QGIS. Utile pour signaler un bug.

## Résolution des problèmes

| Problème | Solution |
|---|---|
| *"Le projet QGIS courant n'est pas vide"* | Créez un nouveau projet vide (**Projet → Nouveau**) avant de lancer le plugin |
| *"Chemin introuvable"* | Vérifiez que le fichier ou le dossier existe toujours à l'emplacement sélectionné |
| *"QGIS n'a pas pu lire le projet généré"* | Vérifiez que les données BD TOPO® sont en version 2.x ou 3.x et que la structure des dossiers est correcte |
| Version SHP non détectée | Assurez-vous d'avoir sélectionné le dossier racine (celui qui contient les sous-dossiers thématiques, et non un sous-dossier) |
| Les couches s'affichent mais sans données | Vérifiez que les noms de fichiers dans le dossier SHP correspondent aux noms attendus (la casse peut différer) |

[Retour au sommaire](index.md)
