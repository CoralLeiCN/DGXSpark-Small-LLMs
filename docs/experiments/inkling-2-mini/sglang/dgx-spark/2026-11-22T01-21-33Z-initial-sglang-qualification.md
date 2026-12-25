# 2026-11-22T01:21:33Z — SGLang qualified below 80% RAM and stopped

Run ID: `RUN-0001`

- Status: resolved
- Phase: engine startup / inference qualification
- Related turns: none
- Repo revision: `b41c654715a2e4391ea040a27c1bcd0edd07c9e9`, plus new Inkling pack
- Host/GPU: aarch64 DGX Spark, NVIDIA GB10, driver 580.178.04, CUDA driver API 13.0
- Host RAM: 130,661,007,360 bytes (121.69 GiB); no Docker services running at preflight
- Container: `lmsysorg/sglang:inkling-2-mini@sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`; ARM64 manifest `sha256:bc811ac7ac68c6fca116a49750baca817b8613a30abface8a347682b55d132e3`
- Engine: SGLang `0.0.0.dev1+g03fde9cc3.d20261120`
- Runtime: Python 3.12.16, PyTorch 2.14.1+cu130, Transformers 5.19.0, FlashInfer 0.7.4, container CUDA 13.0.3
- Model: `thinkingmachines/Inkling-2-Mini`, revision `b85c3cfa615fc413cc9af3379f491b963f3b586a`, mixed NVFP4/MXFP8
- Artifacts: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22-qualification/`

## Command

```bash
docker pull lmsysorg/sglang:inkling-2-mini
uv run --python 3.12 scripts/download_hf_model.py \
  --repo-id thinkingmachines/Inkling-2-Mini \
  --revision b85c3cfa615fc413cc9af3379f491b963f3b586a --max-workers 2
# Retry public download without the cached login:
HF_HUB_DISABLE_IMPLICIT_TOKEN=1 uv run --python 3.12 scripts/download_hf_model.py \
  --repo-id thinkingmachines/Inkling-2-Mini \
  --revision b85c3cfa615fc413cc9af3379f491b963f3b586a --max-workers 2
# Build/start under the host RAM guard; the runner always calls Compose down.
# It uses Compose project inkling-qualification-0e10 and the target compose.yaml.
uv run --no-project --python 3.12 python \
  /home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22-qualification/qualify.py
```

## Error or observation

The first checkpoint download failed with:

```text
401 Client Error
Repository Not Found
OAuth token has expired: "exp" claim timestamp check failed
```

Anonymous access succeeded and began fetching all 14 repository files. Full
download logs, the model configuration, and source recipe are retained in the
artifact directory. Known Docker sandbox restrictions were handled with the
established host execution context; no socket or driver settings changed.

After the image built, the first launch exited before readiness with:

```text
sglang serve: error: ambiguous option: --cuda-graph-max-bs could match
--cuda-graph-max-bs-decode, --cuda-graph-max-bs-prefill
```

The failed launcher supplied `--cuda-graph-max-bs 4` alongside the settings
below. The container exited with code 2 and was removed successfully. Its build,
server, state, memory, and shutdown artifacts are retained under `attempt-1/`.

## Diagnosis and change

The public model exists; the failure was an implicitly loaded expired Hugging
Face credential. `HF_HUB_DISABLE_IMPLICIT_TOKEN=1` removes that credential from
anonymous requests. The new Compose pack sets this option explicitly.

The graph flag was inherited from older SGLang recipes. The pinned image's
`--help` confirms separate decode/prefill graph options. The launcher now uses
`--cuda-graph-max-bs-decode 4 --cuda-graph-max-bs-prefill 4`. The retry built and
reached readiness. All three runtime references (manifest, Dockerfile, Compose)
now pin the successfully pulled image digest.

The [upstream SGLang recipe](https://docs.sglang.io/cookbook/autoregressive/ThinkingMachines/Inkling-2-Mini)
requires a dedicated image because Inkling support is not yet in a released
SGLang version. Its Spark settings use FA4, TP1/EP1, BF16 activations, page size
128, `MAX_JOBS=4`, and a static memory fraction of 0.45. This qualification also
bounds context at 32,768, running requests/decode graph batch size at four, and
chunked prefill at 2,048. The observed prefill graph capture is four tokens.
Larger qualification prompts
used eager prefill, with captured decode graphs. The upstream full prefill graph
backend was retained. Speculative decoding is disabled; native three-pass looping
is unchanged.

The user requires less than 80% total RAM and service shutdown after testing.
Compose sets an 80 GiB cgroup memory cap, no extra swap allowance, and no
automatic restart. Because CUDA allocations may not appear in cgroup accounting,
a host watchdog samples `MemTotal - MemAvailable` every 0.5 seconds and kills
only this qualification's containers at 75%. The guarded lifecycle runner
retains telemetry, tests the API, and shuts down its Compose project on exit.
Its project is `inkling-qualification-0e10`; monitoring services are not started.

## Verification

The manifest is discovered by `uv run infer models`; Bash syntax and Compose
configuration validation pass. The existing launcher/configuration checks pass
(`63 passed`). Live tests are explicitly gated behind `INKLING_SERVICE_TESTS=1`.

This is functional qualification, not a performance experiment: readiness and
model identity, exact text, streaming, image input, and a tool-call round trip.
No throughput, latency, or benchmark comparison is claimed.

The corrected attempt started at **03:00:50Z**, finished loading weights at
**03:03:30Z**, and passed readiness at **03:05:19Z**. Logs identified the loaded
architecture as `Inkling2LoopForConditionalGeneration` with `quant=inkling2`.
The engine's normal startup warmup completed before functional tests.

```bash
inkling_artifacts=/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22-qualification
INKLING_SERVICE_TESTS=1 INKLING_TEST_ARTIFACTS="${inkling_artifacts}/api" \
  uv run --no-sync pytest -q \
  models/inkling-2-mini/sglang/targets/dgx-spark/tests/test_service.py
```

Result: **5 passed**. The captured API evidence verifies:

| Check | Observed result |
| --- | --- |
| Health/model identity | `/health` returned 200; `/v1/models` listed `inkling-2-mini` |
| Text | `17 + 25` returned exactly `42` |
| Streaming | Exact requested final text, stop finish reason, and `[DONE]` marker |
| Image | Deterministic 128px red PNG returned `Red` |
| Tool round trip | Parsed `get_weather` arguments were `{"city":"London"}`; the standard API assistant message was accepted on replay and the supplied tool result produced an answer containing 18 degrees Celsius |

The shared `inferpack.cli._validate` implementation also passed with the model
manifest and port 30000, returning `DGX Spark Inkling ready`. The artifact runner
calls it directly because this experiment uses an explicit Compose project,
while the normal CLI derives a checkout-scoped project name.

Across **12,001 samples** collected in monitor segments at 0.5-second intervals
during downloads, startup, and validation, peak host usage was
**66,439,147,520 bytes = 61.8763 GiB**, or
**50.8485% of 121.6875 GiB**, at **03:04:13.799531Z**. Maximum observed swap use
was **zero**. Neither the 75% safety stop nor the user's 80% ceiling was reached.
This is sampled physical host usage, calculated from `MemTotal - MemAvailable`.

All API tests and shared validation completed by **03:05:38Z**. Compose shutdown
returned 0 and removed the container and network by **03:05:41Z**. An independent
host verification at **03:06:22Z** found no running Docker containers, no GPU
compute processes, and connection refused on port 30000. Post-shutdown host
usage was 2.78%.

Evidence: `runtime-versions.log`, `launch-help.log`, `image-pull.log`,
`attempt-1/`, `server.log`, `service-tests.log`, `shared-validation.log`,
`api/*.json`, `down.log`, `lifecycle-status.json`, the timestamped memory JSONL
files, and `final-verification.json` in the artifact directory. The tested
launcher and image configuration are in the
[deployment pack](../../../../../models/inkling-2-mini/sglang/targets/dgx-spark/).

## Lesson

Check anonymous access before treating a public model's 401 as a missing or
gated repository. Qualify new architectures with their dedicated runtime and
watch total unified host RAM separately from SGLang's static allocation fraction.
Check the pinned runtime's argument parser before carrying flags forward from
older packs; even graph batch bounds can split into phase-specific options.

## Next step

None for functional qualification. The configured 32K context and admission of
four requests were not load-tested; live checks used short prompts sequentially.
Performance tuning and DSpark were outside this experiment.
