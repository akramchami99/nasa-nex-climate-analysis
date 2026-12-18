# Contrôle des températures de 2005 à 2014

Je vérifie que les valeurs utilisées par Spark correspondent aux données disponibles dans les fichiers NASA. L'unité de comptage est une cellule pour une journée. Une même cellule présente pendant 365 jours compte donc 365 fois.

## Du fichier brut à la moyenne

1. [init.sh](../pipelines/ingestion/nex/init.sh) télécharge les fichiers et vérifie leur taille et leur empreinte SHA-256. [import.sh](../infrastructure/hadoop/import.sh) copie les originaux dans HDFS.
2. [qualite.py](../pipelines/batch/climat/qualite.py) compare les dix fichiers HDFS aux [empreintes SHA-256](../pipelines/ingestion/nex/empreintes.sha256) calculées sur mes téléchargements locaux. Les dix correspondent. Ce contrôle vérifie la copie. Les empreintes proviennent de mon ordinateur, sans certification de la NASA.
3. [temperatures.py](../pipelines/batch/climat/temperatures.py) vérifie la grille, l'unité en kelvins et chaque date. Une année incomplète ou décalée arrête le calcul.
4. NetCDF4 masque les valeurs absentes. Le calcul exclut les cellules masquées et les autres valeurs non finies du numérateur et du dénominateur. Je ne remplace aucune température manquante par 0 °C.
5. Le calcul pondère chaque cellule valide par le cosinus de sa latitude. Je soustrais 273,15 à la moyenne pondérée en kelvins. Pour le seuil de chaleur, je compare directement chaque valeur à 308,15 K avant de calculer la proportion de surface concernée.

Par exemple, le 1er août 2014 à 30,625° S et 64,375° O, la valeur simulée de 290,9636 K donne 17,81 °C. Dans la zone Sud, 18 322 cellules sur 210 240 ont une valeur ce jour-là. La moyenne pondérée est de 17,53 °C.

## Bilan sur dix ans

| Zone | Cellules-jours lues | Masquées | Retenues |
|---|---:|---:|---:|
| Nord | 1 398 862 080 | 760 828 464 | 638 033 616 |
| Tropiques | 988 669 440 | 724 841 656 | 263 827 784 |
| Sud | 767 796 480 | 700 884 536 | 66 911 944 |
| Total | 3 155 328 000 | 2 186 554 656 | 968 773 344 |

Le [bilan par année et par zone](../resultats/qualite-2005-2014.csv) ne contient aucune valeur non finie supplémentaire. Une partie de la grille reste masquée, notamment sur les océans. Le pourcentage de cases exclues mesure la couverture de la grille. Il ne mesure ni la part de surface touchée par la chaleur ni le taux de fichiers corrompus.

Je compare aussi les effectifs du contrôle aux effectifs enregistrés dans le Parquet journalier. Les 10 956 couples date et zone sont uniques et tous les effectifs correspondent.

## Deux contrôles à des échelles différentes

- [Cellules extrêmes](../resultats/extremes-2005-2014.csv) · J'ai choisi de signaler les valeurs inférieures à -90 °C ou supérieures à 60 °C. Les 89 dépassements se situent dans les tropiques en 2010. Le 9 mai, le modèle donne 68,97 °C à 14,375° N et 32,875° E. Cette valeur simulée mérite une vérification avant toute interprétation comme record.
- [Journées atypiques](../resultats/alertes-2005-2014.csv) · Pour chaque zone et chaque mois du calendrier, je rassemble les moyennes journalières des dix années. Je calcule leur moyenne et leur écart-type de population. Sept journées se situent à plus de trois écarts-types de leur groupe. Par exemple, le 30 août 2008 dans le Sud, la moyenne atteint 23,846 °C contre 19,658 °C pour les journées d'août.

Ces seuils sont des choix exploratoires. Les valeurs signalées restent dans les résultats. Un pic local peut avoir très peu d'effet sur la moyenne d'une zone entière.

## Suivre l'exécution dans Spark

Relancer [l'étape 4 du README](../README.md#reproduire-le-calcul) après le calcul complet. Ouvrir [Spark UI](http://localhost:4040) pendant l'exécution.

- **Architecture** · Le driver lance le programme dans le conteneur master. Le master Spark attribue les ressources. Un exécuteur sur le worker traite les fichiers lus depuis HDFS via WebHDFS. Le NameNode gère les métadonnées et le DataNode conserve les blocs. Avec un seul DataNode et une seule réplique, cette démonstration locale ne tolère pas la perte du disque.
- **Stages et tâches** · Le programme crée dix partitions à partir de la liste des fichiers annuels. Le stage de lecture lance dix tâches, avec deux tâches simultanées au maximum sur les deux cœurs disponibles. Le découpage suit les années, indépendamment des blocs HDFS.
- **Transformations et actions** · `flatMap` produit les lignes de contrôle et les cellules extrêmes. `filter` sépare les deux types. Le premier `count()` déclenche le calcul. Les écritures CSV déclenchent aussi des jobs.
- **Cache** · Dans **Storage**, suivre les partitions mémorisées. Le cache permet de réutiliser les contrôles pour les comptages puis les exports sans relire chaque NetCDF à chaque action.
- **Shuffle** · Dans **Stages**, observer les colonnes Shuffle Read et Shuffle Write. Les agrégations par mois et par zone rassemblent les journées de plusieurs années. Spark peut adapter le nombre de partitions après cet échange.
- **Traitement par lots** · Les dix fichiers NEX sont déjà disponibles au lancement. Le [flux FIRMS](FIRMS.md) utilise séparément Kafka et Structured Streaming pour les observations récentes.


## Comment je combine les températures et les précipitations

Le [traitement journalier](../pipelines/batch/climat/hydro.py) associe les dix paires de fichiers avec leur année. Je vérifie les empreintes des précipitations avec [pr.sha256](../pipelines/ingestion/nex/pr.sha256). Je contrôle les dates, les unités et les coordonnées avant d'utiliser les deux variables sur les mêmes cellules valides.

- Je retire 273,15 aux températures en kelvins. Je multiplie le flux moyen de précipitations en kg/m²/s par 86 400 secondes pour obtenir des mm par jour, neige comprise en équivalent eau.
- Je rattache chaque centre de cellule à un territoire. Je garde au moins 20 cellules par territoire. Le poids de chaque cellule est proportionnel au cosinus de sa latitude, car sa superficie diminue vers les pôles.
- Pour chaque cellule, je compte les jours à 35 °C ou plus, ceux à 40 °C ou plus, les jours secs sous 1 mm et les fortes précipitations à partir de 20 mm. Un jour chaud et sec doit remplir les deux conditions au même endroit et le même jour. Les résultats nationaux sont des moyennes de ces nombres de jours.
- Je calcule la plus longue suite de jours secs par cellule avant la moyenne nationale. Le compteur repart à zéro le 1er janvier. Une période qui traverse le changement d'année est donc coupée.

## Comment je repère un déficit

Le [second calcul Spark](../pipelines/batch/climat/indicateurs.py) compare chaque mois à la moyenne du même mois sur 2005 à 2014, année étudiée comprise. Pour la température, un écart positif indique un mois plus chaud.

Pour la pluie, j'additionne trois mois consécutifs. Je soustrais ce cumul à la moyenne des cumuls qui finissent le même mois. Un déficit positif indique donc un manque. Par exemple, de février à avril 2009 au Maroc, le modèle donne 20,26 mm contre 101,07 mm en moyenne, soit 80,81 mm de moins.

Les deux premiers mois de 2005 manquent de recul. Il reste 118 fenêtres par territoire, neuf références pour chaque fin de période en janvier ou février et dix pour les autres mois. Je masque les pourcentages si la référence est inférieure à 10 mm. Les fenêtres se chevauchent. Ce calcul décrit une sécheresse météorologique sur une période courte. Il ne mesure ni les réserves d'eau du sol ni un indice SPI.
