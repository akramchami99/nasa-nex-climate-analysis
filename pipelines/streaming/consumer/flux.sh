#!/bin/sh
set -eu
cd /projet
jars=$(printf '%s,' /projet/firms/jars/*.jar)
exec /opt/spark/bin/spark-submit --master spark://master:7077 --conf spark.cores.max=1 --jars "${jars%,}" /projet/pipelines/streaming/consumer/flux.py "$@"
