# 2026-12-26T04:22:24Z · Local Muse deployment pack qualified and stopped

Run ID: `RUN-0009`

- Status: resolved
- Phase: build, readiness and API qualification
- Related turns: [main sweep](2026-12-26T02-45-05Z-admission64-sweep.md), [prefill comparison](2026-12-26T04-12-56Z-prefill16384.md)
- Host and engine — DGX Spark GB10, ARM64, driver `580.178.04`, SGLang source `871b8b40bbc70334b8384e1d7f8f60dcc05a7b00`, Torch `2.14.1+cu130`, FlashInfer `0.7.7`, kernel `0.4.12`.
- Base image — local `dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels`, `sha256:3873f0dab9500254525f45c7f22d60599a927d73a4e44b826ddb0d73a19d22fa`.
- Model — `meta-models/Muse-Glimmer-1.5-30B-NVFP4`, revision `10be8b0abc62ea899ac715f7d9ad29517b203604`, ModelOpt mixed precision.
- Checkout — `28a0b9682788c61025dbf941f13b7dd0b16bb108` with the new local Muse files. The exact qualification commands are in the artifacts.
- Deployed image — `dgxspark/muse-glimmer-1.5-30b-nvfp4-sglang:0.1.0`, `sha256:d4c1f52459b3519e5dc2ef7ef55f3d23fe6dd062447d0e9cc63ea9b5bb79704a`.
- [Artifacts](/home/coral/inference-artifacts/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T02-44-55Z-concurrency) — `qualify.sh`, `pack-*` and `shutdown.txt`.

## Change and verification

The [pack](../../../../../models/muse-glimmer-1.5-30b-nvfp4/sglang/targets/dgx-spark/) wraps the local ARM64 runtime,
mounts the exact cached snapshot read-only and restores normal health
checks. It publishes port 30000 only on loopback. This is an API smoke
check after the timed runs.

```bash
export UV_OFFLINE=1
model=muse-glimmer-1.5-30b-nvfp4
scripts/deploy "$model" --engine sglang --target dgx-spark
# Wait for healthy
scripts/validate "$model" --engine sglang --target dgx-spark
scripts/stop "$model" --engine sglang --target dgx-spark
```

Docker was healthy at 04:27:05 UTC with zero restarts and no OOM. The
server reported effective admission 64, BF16 KV, 65,536 total tokens,
32,768 context, static fraction 0.55, 8,192-token prefill chunks, Marlin
FP4, FlashInfer and language-only inference. The validator returned
`323` for 17 × 19. Metrics included a positive estimated FLOP counter.

Compose removed the service and project network by 04:28:04 UTC. At
04:28:16 UTC the original service and all three benchmark containers
were stopped with exit code 0. Neither port 30000 nor 30001 had a listener.
The GPU compute-process list was empty.

## Lesson

A benchmark that launches a local image directly does not exercise the
normal entrypoint, health probe or shared validator. Check the deployed
scheduler limits and a complete response through the pack before relying on
the measured configuration. The local base and cached weights remain
prerequisites for this deployment.
