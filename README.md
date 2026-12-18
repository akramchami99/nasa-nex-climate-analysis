# NASA NEX | Températures et précipitations

Je cherche à comprendre où la chaleur et le manque de pluie se produisent ensemble. Je compare ensuite ces résultats aux détections de feu par satellite.

J'utilise la simulation historique [NASA NEX-GDDP-CMIP6](https://registry.opendata.aws/nex-gddp-cmip6/), modèle ACCESS-CM2, membre r1i1p1f1, de 2005 à 2014. Les dates servent à étudier les saisons du modèle. La météo réelle d'un jour donné peut être différente.

## Ouvrir le tableau de bord

Depuis la racine du projet, avec Docker Desktop en marche, lancer dans PowerShell

```powershell
docker compose up -d --build dashboard
```

Ouvrir [Streamlit](http://localhost:8501). Les CSV de `resultats/` suffisent pour la consultation. La première page compare le Maroc et le Brésil. Essayez de passer de 35 à 40 °C pour voir le classement s'inverser.

- **Climat** regroupe les températures, les précipitations, la sécheresse et l'atlas par zone.
- **Incendies et satellites** regroupe les corrélations, le suivi après un feu, les huit pays et le flux européen.

## Reproduire le calcul

### 1. Démarrer Hadoop et Spark

```powershell
docker compose build master dashboard producteur
docker compose up -d --no-build namenode datanode master worker
docker compose exec -T namenode hdfs dfsadmin -report
```

Attendre un DataNode actif. HDFS stocke les fichiers sur le disque du DataNode. Le NameNode conserve leur emplacement. Avec PySpark, j'écris les calculs en Python et Spark distribue les tâches au worker local.

### 2. Télécharger et importer les deux variables

```powershell
docker compose run --rm download
docker compose run --rm download pr
docker compose exec -T namenode sh /import.sh
docker compose exec -T namenode sh /import.sh pr
docker compose exec -T namenode hdfs dfs -du -h /nasa/brut
```

Les listes [tasmax](pipelines/ingestion/nex/files.txt) et [pr](pipelines/ingestion/nex/pr.txt) donnent les URL des 20 fichiers NetCDF. Prévoir environ 4,66 Go pour les originaux locaux et autant dans HDFS, en plus des images Docker, des archives FIRMS et des résultats. Les températures restent dans `/nasa/brut` et les précipitations dans `/nasa/brut/pr`.

### 3. Préparer les frontières et les observations FIRMS

Installer Shapely une seule fois dans le répertoire partagé. Le téléchargement conserve les archives déjà présentes. La copie avec `-f` remplace les fichiers HDFS de même nom par les copies locales.

```powershell
docker compose exec -T master pip3 install --target firms/geo --no-deps shapely==2.0.6
docker compose exec -T master python3 pipelines/ingestion/firms/archives_monde.py
docker compose exec -T namenode sh -c 'hdfs dfs -mkdir -p /nasa/firms/historique /nasa/firms/brut-monde && hdfs dfs -put -f /entree/firms/monde/* /nasa/firms/brut-monde/ && hdfs dfs -put -f /entree/firms/historique/*.csv /nasa/firms/historique/'
```

### 4. Lancer les traitements dans l'ordre

```powershell
docker compose exec -T master sh pipelines/batch/lancer.sh temperatures
docker compose exec -T master sh pipelines/batch/lancer.sh qualite
docker compose exec -T master sh pipelines/batch/lancer.sh hydro
docker compose exec -T master sh pipelines/batch/lancer.sh monde
docker compose exec -T master sh pipelines/batch/lancer.sh pays
docker compose exec -T master sh pipelines/batch/lancer.sh pays --mensuel
docker compose exec -T master sh pipelines/batch/lancer.sh indicateurs
docker compose exec -T master sh pipelines/batch/lancer.sh decalages
```

Le calcul `hydro` utilise les frontières pour regrouper 3 652 jours par territoire. Il écrit 19 440 lignes mensuelles en Parquet dans `/nasa/hydro/mensuel`. Le calcul `indicateurs` utilise aussi les détections mensuelles. Il produit les [bilans annuels](resultats/bilans-2005-2014.csv), les [écarts mensuels](resultats/hydro-2005-2014.csv) et les [corrélations avec les feux](resultats/liens-feux-2005-2014.csv).

Dans « Climat et feux », le calcul `decalages` permet de comparer les [périodes sèches et chaudes](resultats/periodes-feux-2005-2014.csv) puis les [conditions des mois précédents](resultats/decalages-2005-2014.csv).

Suivre [HDFS](http://localhost:9871), [Spark](http://localhost:8081) et le [calcul en cours](http://localhost:4040). Utiliser `docker compose --profile flux --profile web stop` pour arrêter les services en conservant les volumes.

## Retrouver les fichiers

- `infrastructure/` contient la configuration Spark et l'import Hadoop.
- `pipelines/ingestion/` récupère les sources. `pipelines/batch/` calcule les résultats. `pipelines/streaming/` gère Kafka.
- `dashboard/app.py` pilote les pages dans `dashboard/views/`. Le dossier `data/` reste local.
- [Qualité et méthode](docs/QUALITE.md) · [Sélection des huit pays](docs/MONDE.md) · [MODIS et Kafka](docs/FIRMS.md)
- [Présentation](docs/PRESENTATION.md) · [Déroulé de la démo](docs/SCRIPT.md)
