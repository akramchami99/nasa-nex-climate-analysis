# Chaleur, pluie et incendies de 2005 à 2014

## Ma question

Est-ce que les endroits qui connaissent beaucoup de journées chaudes sont aussi ceux qui manquent de pluie ? Et les mois les plus secs correspondent-ils aux pics de détections de feu ?

## Mon travail

J'ai récupéré deux variables de NASA NEX, la température maximale quotidienne et les précipitations. J'ai gardé le même modèle et les mêmes années pour comparer les cellules de la grille jour par jour. J'ai stocké les originaux dans HDFS et utilisé PySpark pour calculer des indicateurs sur 162 territoires. Streamlit affiche les résultats préparés par Spark.

## Trois résultats à expliquer

1. **Le seuil change le classement.** À partir de 35 °C, le Brésil compte en moyenne 49,2 jours par an contre 40,9 au Maroc. À 40 °C, le Maroc passe devant avec 6,5 jours contre 2,8. Une moyenne annuelle seule ne décrit pas les extrêmes.
2. **Le lien entre chaleur et manque de pluie varie.** Dans la simulation, la corrélation entre l'écart de température du mois et le déficit de pluie sur trois mois atteint +0,76 en Australie, +0,22 au Maroc et -0,05 en France. J'utilise les mêmes mois du calendrier comme référence pour tenir compte des saisons.
3. **La saison compte aussi pour les feux.** Sur les douze mois types, le lien entre chaleur et détections atteint +0,85 au Brésil et -0,82 au Tchad. Les périodes sèches coïncident davantage avec les détections dans les huit pays. Après retrait du cycle saisonnier, la corrélation entre déficit sur trois mois et écart de détections se situe entre -0,14 et +0,09.

## Ce que je peux conclure

Les détections FIRMS sont des observations. NASA NEX simule le climat historique avec un modèle. Pour étudier un incendie précis, il faudrait des relevés météo locaux aux dates de l'événement. Les dix années étudiées ne suffisent pas à établir une tendance climatique de long terme.

J'ai donc aussi étudié les images MODIS avant et après un feu. Sur ce site, les pixels brûlés ont perdu davantage de couverture arborée et leur surface s'est réchauffée par rapport aux voisins. [La comparaison](FIRMS.md) porte sur sept pixels brûlés. Elle laisse ouverte la question de l'effet sur la température de l'air.
