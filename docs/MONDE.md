# Huit pays, deux périodes et trois classements

## Comment les pays ont été choisis

J’ai pris le [relevé mondial FIRMS MODIS sur sept jours](https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Global_7d.csv) téléchargé le 17 décembre 2026. Le premier et le dernier jour UTC sont partiels. Le fichier contient 46 426 lignes. Je retire les doublons par date, heure, satellite et coordonnées, puis je garde les détections avec une confiance d’au moins 30 et une puissance valide. Les [frontières Natural Earth au 1:50 millions](https://www.naturalearthdata.com/downloads/50m-cultural-vectors/50m-admin-0-countries-2/) permettent d’attribuer chaque point à un territoire. 234 points filtrés restent sans attribution et sont exclus du classement.

Le [classement complet du relevé](../resultats/monde-2026-12-17.csv) sert à sélectionner huit pays. Le choix de décembre favorise certaines saisons des feux. La comparaison historique porte uniquement sur ces pays. Les données récentes peuvent inclure des sources industrielles.

## Que comparent les graphiques ?

Les 80 fichiers annuels sont présents. Les archives de Guinée ne contiennent aucune ligne en juillet 2008, août 2009 et septembre 2012. La page « Huit pays » compte zéro détection enregistrée pour ces périodes et garde tous les jours au dénominateur. Une couverture incomplète pourrait donc diminuer les moyennes. Cela ne permet pas de confirmer une absence de feu.

- **Volume** · Les archives nationales de 2005 à 2014 sont filtrées selon les [critères FIRMS](FIRMS.md). Les détections MODIS de type 0 correspondent à des feux de végétation présumés. Plusieurs pixels peuvent provenir du même événement.
- **Densité** · Le total est ramené à 100 000 km². La superficie est une approximation calculée sur la grille NEX de 0,25° à partir des centres des cellules situés dans le pays. Les frontières et les littoraux sont donc approximatifs. Toute la surface du pays entre dans le dénominateur, y compris les déserts.
- **Saisons** · Le nombre de détections de chaque mois est divisé par son nombre de jours sur dix ans. La couleur de la carte thermique est relative au maximum de chaque pays. Le losange représente le maximum des températures mensuelles simulées, pondérées par la superficie des cellules valides.
- **Corrélation** · Les deux séries comportent douze valeurs par pays. Pearson compare leur saisonnalité. La météo observée le jour d’un feu, les causes du feu, sa surface et les dommages ne sont pas mesurés ici. La forte agrégation géographique peut masquer des écarts entre régions.

## Reproduire les calculs

Suivre les [étapes 3 et 4](../README.md#reproduire-le-calcul). Le lien mondial est glissant. Une nouvelle installation récupère donc une autre semaine et écrit un CSV daté. Le tableau conserve le classement de référence de décembre pour rester cohérent avec les 80 archives sélectionnées.

Le calcul des [corrélations](FIRMS.md) exclut les trois mois absents de Guinée. Les [cycles mensuels](../resultats/pays-2005-2014.csv) et [bilans nationaux](../resultats/classement-2005-2014.csv) gardent la convention du classement historique.
