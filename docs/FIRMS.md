# Incendies et satellites

## Chaleur, pluie et détections

J'ai utilisé les [archives de huit pays](MONDE.md). Je garde les points de type 0, de confiance au moins égale à 30 et de puissance radiative positive ou nulle. Je retire les doublons sur la date, l'heure, le satellite et les coordonnées. Il reste 12 283 456 détections. Un grand incendie peut produire plusieurs points.

Dans les [corrélations](../resultats/liens-feux-2005-2014.csv), je distingue deux questions.

1. Pendant quels mois observe-t-on le plus de détections ? Je compare douze moyennes mensuelles. Pour la pluie, je soustrais la moyenne quotidienne du mois à celle de la décennie. Plus la valeur est élevée, plus le mois est sec. Je compte les détections par jour pour tenir compte de la durée des mois.
2. Un mois inhabituellement sec s'accompagne-t-il de plus de détections que d'habitude ? Je retire le cycle saisonnier et compare les écarts de détections au déficit sur trois mois et à l'écart de température du dernier mois. Les trois mois absents des archives de Guinée sont exclus. Il reste 115 couples pour ce pays et 118 pour chacun des autres.

Une corrélation de Pearson proche de +1 indique que les deux séries montent ensemble. Près de -1, elles évoluent en sens opposé. Près de zéro, le lien linéaire est faible. La simulation NEX ne reproduit pas forcément les conditions des incendies observés. Les fenêtres se recouvrent et les moyennes nationales cachent des écarts locaux.

## Saison sèche ou saison chaude ?

Le [calcul PySpark](../pipelines/batch/incendies/decalages.py) examine les douze périodes possibles de trois mois consécutifs, y compris décembre à février. Je choisis le cumul moyen de précipitations le plus faible et la moyenne des trois températures maximales mensuelles la plus élevée. Les données de feu n'interviennent pas dans ce choix.

| Pays | Trois mois les plus secs | Part des détections | Trois mois les plus chauds | Part des détections |
|---|---|---:|---|---:|
| Tchad | Décembre à février | 62,2 % | Avril à juin | 2,1 % |
| Ghana | Novembre à janvier | 85,6 % | Février à avril | 13,8 % |
| Brésil | Juillet à septembre | 60,7 % | Août à octobre | 71,0 % |

Dans sept pays sur huit, les trois mois les plus secs regroupent davantage de détections que les trois plus chauds. Au Brésil, les deux périodes ont août et septembre en commun. Un même point peut donc entrer dans les deux colonnes.

Je divise ensuite le nombre de détections par le nombre de jours renseignés, puis je compare le taux de chaque période avec celui des neuf autres mois. Le taux de la période sèche est supérieur dans 76 des 77 couples pays-année complets. La seule exception se trouve en Australie. Pour ce test, je regroupe les mois par année civile, même quand la saison traverse décembre. Les trois années incomplètes de Guinée sont exclues de ce décompte.

## Est-ce que le climat des mois précédents apporte une information ?

Je retire la moyenne de chaque mois du calendrier, puis je décale les indicateurs climatiques de zéro à trois mois. Je conserve les mêmes dates de détections pour chaque décalage, de juin 2005 à décembre 2014. Il reste 115 dates par pays, 112 en Guinée. Le premier tableau utilise davantage de dates car il ne nécessite aucun décalage.

Deux mois avant les détections, la corrélation avec la part de jours chauds et secs atteint +0,36 au Soudan du Sud et -0,34 au Nigeria. En séparant les dates de détection avant et après janvier 2010 (janvier compris dans la seconde période), les signes restent les mêmes dans les deux pays. Cette vérification conserve les références mensuelles de la décennie entière.

Ces [128 coefficients](../resultats/decalages-2005-2014.csv) sont exploratoires. Les fenêtres se recouvrent, les pays ont été retenus à partir d'une semaine de détections et le climat est simulé. Pour vérifier un mécanisme local, il faudrait des relevés météo aux lieux et aux dates des feux, ainsi que des données sur la végétation et les départs de feu.

## Que devient la zone après le feu ?

J'ai étudié une zone autour de 39,6° N et 5,4° O en juillet 2005. Les fichiers proviennent de [l'API MODIS du centre ORNL](https://modis.ornl.gov/rst/api/v1/). Je regroupe les mesures sur la grille de température de surface, à environ 1 km.

- [MCD64A1](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD64A1) donne la date de brûlage. Je garde quatre sous-pixels valides (QA = 3), tous brûlés entre les jours 196 et 212 ou tous sans brûlage enregistré ce mois-là.
- [MOD44B](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD44B) estime la part de surface couverte par les arbres. Je demande au moins dix sous-pixels de qualité 0.
- [MOD11A2](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD11A2) mesure la température de surface de jour. Je garde au moins quatre des six périodes de huit jours débutant entre les jours 225 et 265, avec les deux premiers bits de qualité à zéro.

Je suis les mêmes 7 pixels brûlés et 63 voisins sur les six années retenues. Je compare 2002 à 2004 avec 2006 à 2008. L'année du feu est exclue.

| Groupe | Arbres avant | Arbres après | Surface avant | Surface après |
|---|---:|---:|---:|---:|
| Brûlé | 29,43 % | 19,98 % | 31,94 °C | 32,55 °C |
| Voisin | 29,17 % | 27,44 % | 31,67 °C | 31,20 °C |

En retirant le changement des voisins à celui des pixels brûlés, j'obtiens **-7,73 points de couverture arborée et +1,09 °C**. Le calcul utilise les valeurs avant arrondi. Ce petit échantillon ne permet pas de conclure que la perte d'arbres provoque des canicules. Les températures mesurées concernent la surface et les voisins ont pu brûler à d'autres dates.

```powershell
docker compose exec -T master python3 pipelines/ingestion/modis/site.py
docker compose exec -T namenode sh -c 'hdfs dfs -mkdir -p /nasa/firms/site && hdfs dfs -put -f /entree/firms/site/*.json /nasa/firms/site/'
docker compose exec -T master sh pipelines/batch/lancer.sh apres_feu
```

### Lire la carte et le suivi annuel

Sur la grille de 15 cases par côté, les cases grises ne font pas partie de la comparaison. Le signe « + » indique que la couverture arborée a diminué et que la surface s'est réchauffée entre les deux périodes. Les sept pixels brûlés réunissent les deux conditions, contre 6 voisins sur 63. Même une petite variation compte. Ces pixels proches ne représentent pas sept incendies indépendants.

Dans la zone brûlée, le couvert passe de 29,4 % en moyenne avant le feu à 15,8 % en 2006, puis à 24,8 % en 2008. Il remonte sur ces trois années. En 2009, six voisins ne passent plus le contrôle de qualité pour les arbres. Je limite donc ce graphique à 2008.

Pour la température de surface, les 70 pixels sont disponibles jusqu'en 2009. L'écart entre les deux zones vaut +2,45 °C en fin d'été 2005, après le feu, puis +0,36 °C en 2009. Ces écarts annuels comparent directement les deux groupes. Le bilan de +1,09 °C compare leurs changements sur deux périodes de trois ans, en excluant 2005 et 2009.

[Mesures par pixel](../resultats/modis-pixels.csv) · [Résultats annuels](../resultats/modis-annuel.csv) · [Comparaison](../resultats/modis-comparaison.csv)

## Flux européen avec Kafka

Avec le cluster démarré, installer les dépendances une fois puis lancer le producteur et le consommateur.

```sh
docker compose build producteur
docker compose exec -T master python3 pipelines/ingestion/firms/telecharger.py --kafka
docker compose up -d --no-build kafka producteur streaming
docker compose logs --tail 10 producteur streaming
```

Ouvrir [Spark UI du flux](http://localhost:4041) puis **Flux européen** dans [Streamlit](http://localhost:8501). Pour lancer Streamlit, suivre la section tableau de bord du README.

- [producteur.py](../pipelines/streaming/producer/producteur.py) consulte le [CSV public MODIS Europe des dernières 24 heures](https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Europe_24h.csv) au démarrage puis toutes les 15 minutes. Aucune clé API n'est nécessaire pour ce fichier. Le délai des observations dépend des satellites.
- Chaque version du fichier brut est archivée sous `/nasa/firms/brut-europe` avec son empreinte SHA-256. Le producteur publie les nouveaux pixels dans le topic Kafka `firms-europe` à trois partitions. La clé combine date UTC, heure, satellite et coordonnées.
- [flux.py](../pipelines/streaming/consumer/flux.py) lit Kafka avec Spark Structured Streaming, vérifie les valeurs et dédoublonne les clés avec un filigrane de 48 heures sur le temps d'acquisition. Le checkpoint sous `/nasa/firms/europe/checkpoint` conserve les offsets et l'état pour la reprise.
- Les nouveaux lots sont écrits en Parquet sous `/nasa/firms/europe/points`. À chaque lot non vide, Spark recalcule les heures des 24 dernières heures sous `/nasa/firms/europe/heures` et exporte `resultats/direct.csv` localement. Le tableau indique la date de cet export. En l'absence de nouveaux points, il conserve le dernier bilan.
- Le flux européen inclut tous les niveaux de confiance et peut inclure des sources industrielles. Il ne sert pas au calcul historique.

### Démonstration

```sh
docker compose exec -T kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server kafka:9092 --topic firms-europe
docker compose exec -T namenode hdfs dfs -ls /nasa/firms/europe
docker compose logs --tail 5 producteur streaming
```

Lors du test, le même fichier publié deux fois a fait avancer les offsets Kafka. Le dédoublonnage de Spark a conservé un seul lot de huit détections. Le bilan en a affiché six dans les 24 heures précédant l'export. Le contenu varie à chaque acquisition.

Le flux réserve un cœur du worker. Pour libérer les deux cœurs avant de rejouer le calcul historique, arrêter le flux avec `docker compose stop producteur streaming kafka`. Pour le reprendre, utiliser `docker compose up -d --no-build kafka producteur streaming`. Le stockage local ne comporte qu'un broker et un DataNode. Les volumes persistent, mais le projet ne couvre pas la perte d'un disque.

Les observations MODIS de Terra et Aqua sont fournies par NASA FIRMS et NASA LANCE. [Accès aux données](https://firms.modaps.eosdis.nasa.gov/).
