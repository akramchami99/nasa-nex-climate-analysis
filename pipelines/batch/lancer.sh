#!/bin/sh
set -eu
cd /projet
base=/projet/pipelines/batch
case "${1:-}" in
    temperatures|qualite|hydro|indicateurs|chaleur) script="$base/climat/$1.py" ;;
    monde|pays|decalages|apres_feu|analyse) script="$base/incendies/$1.py" ;;
    *) echo "Calcul inconnu. Consulter le README." >&2; exit 1 ;;
esac
shift
exec /opt/spark/bin/spark-submit --master spark://master:7077 \
    --py-files "$base/climat/temperatures.py,$base/commun.py" "$script" "$@"
