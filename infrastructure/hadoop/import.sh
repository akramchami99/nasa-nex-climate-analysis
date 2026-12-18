#!/bin/sh
set -eu
hdfs dfsadmin -safemode wait
case "${1:-}" in
    pr) liste=/pr.txt; dossier=/nasa/brut/pr; shift ;;
    *) liste=/files.txt; dossier=/nasa/brut ;;
esac
hdfs dfs -mkdir -p "$dossier"
tr -d '\r' < "$liste" | while read -r taille url; do
    nom=${url##*/}
    if [ -n "${1:-}" ]; then
        case "$nom" in *"_${1}_v2.0.nc") ;; *) continue ;; esac
    fi
    [ "$(stat -c %s "/entree/$nom")" = "$taille" ] || exit 1
    cible="$dossier/$nom"
    if [ "$(hdfs dfs -stat %b "$cible" 2>/dev/null || true)" != "$taille" ]; then
        hdfs dfs -put -f "/entree/$nom" "$cible"
    fi
done
hdfs dfs -du -s "$dossier"
