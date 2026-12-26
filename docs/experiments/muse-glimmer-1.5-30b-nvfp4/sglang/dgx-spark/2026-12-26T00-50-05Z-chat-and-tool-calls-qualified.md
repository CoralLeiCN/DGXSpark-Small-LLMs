# 2026-12-26T00:50:05Z · SGLang chat and tool calls qualified on DGX Spark

Run ID: `RUN-0004`

- Status: resolved
- Phase: engine startup and inference
- Related turns: [Download recovery](2026-12-25T23-21-09Z-recover-downloads-after-timeout.md), [Cached runtime preflight](2026-12-25T23-49-03Z-cached-runtime-preflight.md)
- Repo revision: `aa69307a82b330434e061af49dc455a15305f639`
- Host: DGX Spark, Linux ARM64, NVIDIA GB10, driver `580.178.04`, Docker `29.6.2`
- Container: `dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels`, image ID `sha256:3873f0dab9500254525f45c7f22d60599a927d73a4e44b826ddb0d73a19d22fa`
- Engine: SGLang source `871b8b40bbc70334b8384e1d7f8f60dcc05a7b00`, Torch `2.14.1+cu130`, FlashInfer `0.7.7`, `sglang-kernel` `0.4.12`
- Model: `meta-models/Muse-Glimmer-1.5-30B-NVFP4`, revision `10be8b0abc62ea899ac715f7d9ad29517b203604`, ModelOpt mixed precision

## Startup failure and fix

All five shards passed SHA-256 verification. Before model loading, the first
local image exited with code 1:

```text
Exception: flashinfer_python is installed with version 0.7.4, which is less than the minimum required version 0.7.7.
```

Argument resolution and the synthetic FP4 Marlin check had passed, but the
full engine launch runs an additional minimum-version check. The cached
image supplied FlashInfer 0.7.4 and `sglang-kernel` 0.4.11. The rebuild uses
FlashInfer 0.7.7 and `sglang-kernel` 0.4.12 and removes the optional
FlashInfer 0.7.4 precompiled caches. SGLang JIT-compiled and autotuned on
the GB10 with `MAX_JOBS=4`.

The engine emitted its CUDA compatibility warning for Torch 2.14.1 built
with CUDA 13.0 against the source's tested CUDA 13.4 combination. This
qualification covers the local image and serving settings below.

## Verified configuration

```bash
docker run --detach --init --pull never --name muse-glimmer-1-5-30b-nvfp4 \
  --gpus all --ipc=host --ulimit memlock=-1 --ulimit stack=67108864 \
  --publish 127.0.0.1:30000:30000 \
  --mount "type=bind,source=$HOME/.cache/huggingface/hub/models--meta-models--Muse-Glimmer-1.5-30B-NVFP4,target=/model-cache,readonly" \
  --env HF_HUB_OFFLINE=1 --env HF_HUB_DISABLE_IMPLICIT_TOKEN=1 --env MAX_JOBS=4 \
  --health-cmd 'curl -fsS http://127.0.0.1:30000/health >/dev/null' \
  --health-start-period 25m --health-interval 30s --health-timeout 10s \
  dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels \
  --model-path /model-cache/snapshots/10be8b0abc62ea899ac715f7d9ad29517b203604 \
  --served-model-name muse-glimmer-1.5-30b-nvfp4 --host 0.0.0.0 --port 30000 \
  --language-model-only --reasoning-parser muse --tool-call-parser muse \
  --kv-cache-dtype bf16 --mem-fraction-static 0.40 \
  --context-length 32768 --max-running-requests 8
```

The scheduler loaded all five shards and 1,619 weight tensors. FlashInfer
autotuning and CUDA graph capture completed. The OpenAI-compatible API
listed the expected model with a 32,768-token context. A chat request
returned `323` as final content with separate reasoning. The automatic
tool-call request produced `lookup_book` with JSON arguments
`{"book_id":"B-318"}` and finish reason `tool_calls`.

Docker reported healthy with zero restarts and no OOM event. The container
was left running with `restart=unless-stopped`. A loopback health request
returned HTTP 200 again after cancellation of the redundant upstream image
pull. Local artifacts are in `.cache/muse-glimmer-sglang/`, including
`first-startup.log` and `smoke.log`.

## Lesson

Check required native-package versions before booting a new SGLang revision on
a reused image. Validate the full server path through health, chat, and the
structured tool response after argument resolution and kernel preflight.
