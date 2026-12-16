# NASA NEX - Températures quotidiennes

Comment varie la surface touchée par les fortes chaleurs au cours de l'année ? Je compare trois bandes de latitude à partir de la température maximale quotidienne, appelée `tasmax`.

Les [données NASA NEX-GDDP-CMIP6](https://www.nccs.nasa.gov/data-collections/nex-gddp-cmip6/) proviennent de la simulation historique ACCESS-CM2, membre r1i1p1f1, version 2.0. Les dix fichiers NetCDF de 2005 à 2014 représentent 2 471 355 237 octets. Chaque année contient une grille de 600 × 1 440 cellules par jour. Les résultats décrivent les simulations de ce modèle. Ils ne permettent pas d'attribuer une évolution du climat à une cause précise.

## Organisation

- `data/` contient les fichiers NetCDF téléchargés localement. Git ignore les données brutes.
- Les scripts à la racine servent à télécharger les fichiers, à les importer dans HDFS et à les traiter avec Spark.
- `resultats/` regroupe les tableaux mensuels et les graphiques.

Projet individuel de [@akramchami99](https://github.com/akramchami99).
