# syntax=docker/dockerfile:1.7

ARG JAVA_BUILD_IMAGE=eclipse-temurin:17-jdk-jammy@sha256:96ac8197b2cbc2bb0f9fbcbf91dbb0015f43b3c76a1cb351892da12e7bb91bed
ARG JAVA_RUNTIME_IMAGE=eclipse-temurin:17-jre-jammy@sha256:c6a5dd70fb24f4e07ef88cbda8efb613a5a649a1af071a41de8eaabd1ee6b5da

FROM ${JAVA_BUILD_IMAGE} AS spark-dist

ARG SPARK_VERSION=4.1.4
ARG SPARK_DIST_URL=https://downloads.apache.org/spark/spark-4.1.4/spark-4.1.4-bin-hadoop3.tgz
ARG SPARK_DIST_SHA512_URL=https://downloads.apache.org/spark/spark-4.1.4/spark-4.1.4-bin-hadoop3.tgz.sha512
ARG SPARK_DIST_ASC_URL=https://downloads.apache.org/spark/spark-4.1.4/spark-4.1.4-bin-hadoop3.tgz.asc

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg tar gzip \
    && rm -rf /var/lib/apt/lists/*

RUN set -eux; \
    archive="/tmp/spark-${SPARK_VERSION}-bin-hadoop3.tgz"; \
    curl --fail --location --retry 4 --retry-all-errors "${SPARK_DIST_URL}" --output "$archive"; \
    curl --fail --location --retry 4 --retry-all-errors "${SPARK_DIST_SHA512_URL}" --output "${archive}.sha512"; \
    curl --fail --location --retry 4 --retry-all-errors "${SPARK_DIST_ASC_URL}" --output "${archive}.asc"; \
    curl --fail --location --retry 4 --retry-all-errors https://downloads.apache.org/spark/KEYS --output /tmp/spark-KEYS; \
    expected="$(grep -Eo '[[:xdigit:]]{128}' "${archive}.sha512" | head -n 1)"; \
    test "${#expected}" -eq 128; \
    printf '%s  %s\n' "$expected" "$archive" | sha512sum --check --status; \
    mkdir -m 0700 /tmp/spark-gnupg; \
    gpg --homedir /tmp/spark-gnupg --batch --import /tmp/spark-KEYS; \
    gpg --homedir /tmp/spark-gnupg --batch --verify "${archive}.asc" "$archive"; \
    mkdir -p /opt; \
    tar -xzf "$archive" -C /opt; \
    ln -s "/opt/spark-${SPARK_VERSION}-bin-hadoop3" /opt/spark; \
    rm -rf "$archive" "${archive}.sha512" "${archive}.asc" /tmp/spark-KEYS /tmp/spark-gnupg

LABEL org.opencontainers.image.title="Spark DuckDB Backend - Spark distribution"
LABEL org.opencontainers.image.source="https://github.com/brunolnetto/spark-duckdb-backend"

FROM spark-dist AS builder

ARG SBT_VERSION=1.13.1
ARG SPARK_UID=1000
ARG SPARK_GID=1000

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash ca-certificates curl git make procps unzip \
    && rm -rf /var/lib/apt/lists/*

RUN set -eux; \
    archive="/tmp/sbt-${SBT_VERSION}.tgz"; \
    base="https://github.com/sbt/sbt/releases/download/v${SBT_VERSION}/sbt-${SBT_VERSION}.tgz"; \
    curl --fail --location --retry 4 --retry-all-errors "$base" --output "$archive"; \
    curl --fail --location --retry 4 --retry-all-errors "${base}.sha256" --output "${archive}.sha256"; \
    expected="$(grep -Eo '[[:xdigit:]]{64}' "${archive}.sha256" | head -n 1)"; \
    test "${#expected}" -eq 64; \
    printf '%s  %s\n' "$expected" "$archive" | sha256sum --check --status; \
    tar -xzf "$archive" -C /opt; \
    ln -s "/opt/sbt/bin/sbt" /usr/local/bin/sbt; \
    rm -f "$archive" "${archive}.sha256"

RUN groupadd --gid "${SPARK_GID}" spark \
    && useradd --uid "${SPARK_UID}" --gid spark --create-home --shell /bin/bash spark \
    && mkdir -p /workspace /home/spark/.sbt /home/spark/.ivy2 \
       /var/lib/spark/work /opt/spark/work \
    && chown -R spark:spark /workspace /home/spark /var/lib/spark \
    && chown spark:spark /opt/spark/work

COPY --chown=spark:spark docker/spark-defaults.conf /opt/spark/conf/spark-defaults.conf

ENV SPARK_HOME=/opt/spark
ENV PATH="${SPARK_HOME}/bin:/usr/local/bin:${PATH}"
ENV HOME=/home/spark
WORKDIR /workspace
USER spark

LABEL org.opencontainers.image.title="Spark DuckDB Backend - Builder"
LABEL org.opencontainers.image.source="https://github.com/brunolnetto/spark-duckdb-backend"

FROM ${JAVA_RUNTIME_IMAGE} AS spark-runtime

ARG SPARK_VERSION=4.1.4
ARG SPARK_UID=1000
ARG SPARK_GID=1000

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash ca-certificates curl procps \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid "${SPARK_GID}" spark \
    && useradd --uid "${SPARK_UID}" --gid spark --create-home --shell /bin/bash spark \
    && mkdir -p /data /var/lib/spark/eventlog /var/lib/spark/work /var/lib/duckdb/tmp \
    && chown -R spark:spark /data /var/lib/spark /var/lib/duckdb /home/spark

COPY --from=spark-dist --chown=spark:spark /opt/spark-${SPARK_VERSION}-bin-hadoop3 /opt/spark
COPY --chown=spark:spark docker/spark-defaults.conf /opt/spark/conf/spark-defaults.conf

ENV SPARK_HOME=/opt/spark
ENV PATH="${SPARK_HOME}/bin:${PATH}"
ENV HOME=/home/spark
ENV SPARK_LOCAL_DIRS=/var/lib/spark/work

WORKDIR /opt/spark
USER spark

LABEL org.opencontainers.image.title="Spark DuckDB Backend - Spark runtime"
LABEL org.opencontainers.image.source="https://github.com/brunolnetto/spark-duckdb-backend"

CMD ["/opt/spark/bin/spark-class", "org.apache.spark.deploy.master.Master", "--host", "spark-master", "--port", "7077", "--webui-port", "8080"]
