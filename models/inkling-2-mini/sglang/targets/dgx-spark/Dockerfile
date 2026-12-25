# syntax=docker/dockerfile:1.7
ARG BASE_IMAGE=lmsysorg/sglang:inkling-2-mini@sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de
FROM ${BASE_IMAGE}

ENV HF_HOME=/root/.cache/huggingface \
    CUDA_HOME=/usr/local/cuda \
    MAX_JOBS=4

WORKDIR /opt/dgxspark
COPY start.sh /opt/dgxspark/start.sh
RUN chmod 0755 /opt/dgxspark/start.sh
EXPOSE 30000
ENTRYPOINT ["/opt/dgxspark/start.sh"]
