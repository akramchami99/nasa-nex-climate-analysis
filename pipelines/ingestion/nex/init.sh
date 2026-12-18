#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
mkdir -p data
liste=files.txt
empreintes=empreintes.sha256
if [ "${1:-}" = pr ]; then liste=pr.txt; empreintes=pr.sha256; shift; fi
count=0
while read -r size url; do
    url=$(printf '%s' "$url" | tr -d '\r')
    if [ -n "${1:-}" ]; then
        case "$url" in *"_${1}_v2.0.nc") ;; *) continue ;; esac
    fi
    file="data/${url##*/}"
    if [ ! -f "$file" ] || [ "$(stat -c %s "$file")" -ne "$size" ]; then
        curl -fsSL --retry 12 --retry-all-errors -C - "$url" -o "$file.part"
        [ "$(stat -c %s "$file.part")" -eq "$size" ] || exit 1
        mv "$file.part" "$file"
    fi
    attendu=$(tr -d '\r' < "pipelines/ingestion/nex/$empreintes" | awk -v nom="${url##*/}" '$2 == nom {print $1}')
    [ -n "$attendu" ] && printf '%s  %s\n' "$attendu" "$file" | sha256sum -c - || exit 1
    count=$((count+1))
done < "pipelines/ingestion/nex/$liste"
[ "$count" -gt 0 ] || { echo "Choisir une année de 2005 à 2014" >&2; exit 1; }
