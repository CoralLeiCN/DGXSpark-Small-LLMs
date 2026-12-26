# Muse Glimmer 1.5 30B NVFP4 on DGX Spark

This experimental pack serves text through SGLang on the Spark with the
[qualified local runtime](../../docs/experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T00-50-05Z-chat-and-tool-calls-qualified.md).
See the [concurrency report](../../docs/reports/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26-muse-concurrency.md) and
[experiment journal](../../docs/experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/README.md).

## Local prerequisites

- ARM64 DGX Spark with Docker Compose GPU support. The Dockerfile adds a launcher
  to the locally built `dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels`
  image. Verify its ID before use. The image is specific to this host and the
  recipe does not provision it on a clean machine.
- Cached Hugging Face model `meta-models/Muse-Glimmer-1.5-30B-NVFP4` at
  `10be8b0abc62ea899ac715f7d9ad29517b203604`, including its blobs. Set
  `HF_CACHE_DIR` to the parent of `hub/` if different from
  `$HOME/.cache/huggingface`. Compose mounts only that model read-only.
- The local base starts SGLang directly. This pack omits the optional generic
  base-image CUDA probe, which assumes it can invoke Python through the image
  entrypoint. Validate the live service after deployment.

## Run locally

From the repository root with port 30000 free, use the standalone deployment
command. The shared monitoring registration requires wildcard publishing.
This service listens only on loopback and exposes its own `/metrics`.

```bash
model=muse-glimmer-1.5-30b-nvfp4
docker image inspect dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels --format '{{.Id}}'
# sha256:3873f0dab9500254525f45c7f22d60599a927d73a4e44b826ddb0d73a19d22fa
scripts/deploy "$model" --target dgx-spark
scripts/status "$model" --target dgx-spark
# Wait for healthy before validating. First kernel compilation takes minutes.
scripts/validate "$model" --target dgx-spark
# When finished
scripts/stop "$model" --target dgx-spark
```

While it is running, use `http://127.0.0.1:30000/v1` locally. For a remote
client, forward the port through an existing SSH connection, for example
`ssh -N -L 30000:127.0.0.1:30000 user@spark-host`.

## Operating range

The [target settings](sglang/targets/dgx-spark/.env.example) allow 64 running
requests. Start with **8 active clients for chat** or **16 for higher capacity**
if a longer initial wait is acceptable. These are load recommendations.
`MAX_RUNNING_REQUESTS` controls scheduler admission. Restricting admission while
keeping more clients connected adds server queue time. The 32,768-token
context limit is per request, while `MAX_TOTAL_TOKENS=65536` is a shared pool.
The experiment used only 190 input and 128 output tokens per request.
The normal deployment includes a health probe. Stop it before isolated measurements.

## Reproduce the sweep

Use the [experiment tools](sglang/targets/dgx-spark/experiments/) on an idle
GPU. The benchmark uses the exact local image ID, offline weights in the
default cache, port 30001 and no Docker health probe. Run each invocation
to completion before starting the next. The preflight requires GPU telemetry
and checks the token counts and actual admission. Per-trial analysis checks
the exported minimum against token timestamps.

```bash
cd models/muse-glimmer-1.5-30b-nvfp4/sglang/targets/dgx-spark/experiments
root="$HOME/inference-artifacts/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/$(date -u +%Y-%m-%dT%H-%M-%SZ)-sweep"
mkdir -p "$root"
cp benchmark.py analyze.py launch.sh "$root/"
run_muse_sweep() (
    set -eu
    label=$1
    slots=$2
    chunk=$3
    shift 3
    container=$(bash launch.sh "$slots" "muse-$label-$$" "$chunk")
    trap 'docker stop --timeout 60 "$container" && docker logs "$container" > "$root/$label-engine.log" 2>&1' EXIT
    curl -fsS --retry 90 --retry-all-errors --retry-delay 5 --max-time 15 http://127.0.0.1:30001/health
    uv run --no-project --python 3.12 python -u benchmark.py "$root/$label" --admission "$slots" --concurrency "$@"
)
run_muse_sweep a64 64 8192 8 16 32 64 4 2 1
run_muse_sweep a8 8 8192 8 16
run_muse_sweep large 64 16384 64
uv run --no-project --python 3.12 python analyze.py "$root/a64" "$root/a8" "$root/large"
```

A first token may precede a long stall. Consult the first-to-second gap,
median and maximum response durations alongside the lowest per-user rate.
The [report](../../docs/reports/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26-muse-concurrency.md) links to the exact commands and
retained runs, including the separate arithmetic checks before warmup.
