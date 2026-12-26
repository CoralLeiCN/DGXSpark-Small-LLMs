#!/usr/bin/env bash
set -eu
limit=${1:?admission limit}
name=${2:?benchmark container name}
chunk=${3:-8192}
docker run --detach --init --pull never --name "$name" \
  --gpus all --ipc=host --ulimit memlock=-1 --ulimit stack=67108864 \
  --publish 127.0.0.1:30001:30000 --no-healthcheck \
  --mount "type=bind,source=$HOME/.cache/huggingface/hub/models--meta-models--Muse-Glimmer-1.5-30B-NVFP4,target=/model-cache,readonly" \
  --env HF_HUB_OFFLINE=1 --env HF_HUB_DISABLE_IMPLICIT_TOKEN=1 --env MAX_JOBS=4 \
  sha256:3873f0dab9500254525f45c7f22d60599a927d73a4e44b826ddb0d73a19d22fa \
  --model-path /model-cache/snapshots/10be8b0abc62ea899ac715f7d9ad29517b203604 \
  --served-model-name muse-glimmer-1.5-30b-nvfp4 --host 0.0.0.0 --port 30000 \
  --language-model-only --reasoning-parser muse --tool-call-parser muse \
  --kv-cache-dtype bf16 --mem-fraction-static 0.55 --max-total-tokens 65536 \
  --context-length 32768 --max-running-requests "$limit" --enable-metrics --enable-mfu-metrics \
  --chunked-prefill-size "$chunk"
