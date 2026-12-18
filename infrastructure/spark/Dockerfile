FROM apache/spark:3.5.1
USER root
RUN pip3 install --no-cache-dir numpy==1.24.4 netCDF4==1.6.5 requests==2.32.3
ENV PYSPARK_PYTHON=python3
USER spark
WORKDIR /projet
