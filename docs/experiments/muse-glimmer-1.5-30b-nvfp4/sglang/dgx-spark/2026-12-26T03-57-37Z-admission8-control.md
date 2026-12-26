# 2026-12-26T03:57:37Z · Eight-slot control at client concurrency 8 and 16

Run ID: `RUN-0007`

- Status: resolved
- Phase: matched exploratory benchmark
- Related turn: [64-slot sweep](2026-12-26T02-45-05Z-admission64-sweep.md)
- Host and engine — DGX Spark GB10, ARM64, driver `580.178.04`, SGLang source `871b8b40bbc70334b8384e1d7f8f60dcc05a7b00`, Torch `2.14.1+cu130`, FlashInfer `0.7.7`, kernel `0.4.12`.
- Image — local `dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels`, `sha256:3873f0dab9500254525f45c7f22d60599a927d73a4e44b826ddb0d73a19d22fa`.
- Model — `meta-models/Muse-Glimmer-1.5-30B-NVFP4`, revision `10be8b0abc62ea899ac715f7d9ad29517b203604`, ModelOpt mixed precision.
- Checkout — `28a0b9682788c61025dbf941f13b7dd0b16bb108` with the new local Muse files. The exact client and launch commands are in the artifacts.
- [Artifacts](/home/coral/inference-artifacts/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T02-44-55Z-concurrency) — `a8/`, `a8-*`, `variant.sh`, `ready.sh`, `follow.sh` and `benchmark.py`.

## Change and protocol

After the previous server stopped, set `--max-running-requests 8`.
Other explicit serving settings matched RUN-0006, including the 8,192-token
prefill chunk, 65,536-token full pool, BF16 KV, static fraction 0.55,
32,768 context, metrics and disabled Docker health probe. SGLang confirmed
eight scheduler slots. It automatically captured decode graphs through batch
8 in this control and batch 64 in RUN-0006. The chat check returned `323`.

```bash
bash variant.sh 8 muse-spark-sweep-20261226-a8 8192
bash ready.sh muse-spark-sweep-20261226-a8 a8
uv run --offline --no-project --python 3.12 python -u "$PWD/benchmark.py" "$PWD/a8" --admission 8 --concurrency 8 16
```

The same loopback client used the identical 190-token workload, zero prompt
reuse and 128 forced greedy output tokens. Both levels ran 3 × 64 measured
requests. Warmup and one rewarm were excluded at each level, 24 + 24
requests at C8 and 32 + 32 at C16. Last 15 s temperature ranges were
11 and 9 °C at C8, 5 and 7 °C at C16. Treat small differences with caution.

## Verification

| C | Requests | Min tok/s/user | Mean tok/s/user | Total tok/s | First token median / max s | Full response median / max s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 192 | 13.29 | 14.57 | 103.75 | 1.237 / 1.377 | 9.859 / 9.971 |
| 16 | 192 | 13.49 | 14.66 | 100.82 | 11.697 / 11.862 | 20.311 / 20.600 |

| C | Queue median ms | Queue max ms | Longest first→second token gap s | Trial minima tok/s/user | Trial totals tok/s | Total SD | Total 95% interval |
| ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| 8 | 0.66 | 1.27 | 1.013 | 13.288, 13.553, 13.428 | 103.888, 103.871, 103.505 | 0.216 | 103.22–104.29 |
| 16 | 9678.68 | 9892.46 | 0.822 | 13.575, 13.542, 13.489 | 100.947, 101.229, 100.278 | 0.489 | 99.60–102.03 |

All 384 measured requests succeeded with no reused prompts, verified from
request records and histogram deltas. The analyzer checked the trial
minima against raw token delivery times. The client finished at 04:12:52 UTC.
The container exited 0 with zero restarts and no OOM. See the
[report](../../../../reports/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26-muse-concurrency.md) for hardware telemetry and the matched comparison.

## Lesson

At C16, median engine queue time was 9.68 s with eight slots. The higher
minimum after first delivery concealed the cost of waiting. With 64 slots,
the minimum fell to 11.38 tok/s but median time to a complete response fell
from 20.31 to 11.52 s. Match client concurrency before comparing server limits.
