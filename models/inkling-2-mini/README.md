# Inkling 2 Mini on DGX Spark

This experimental pack serves
[`thinkingmachines/Inkling-2-Mini`](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
with SGLang on one NVIDIA GB10. The checkpoint uses mixed NVFP4/MXFP8
quantization and accepts text and images. The model revision is pinned to
`b85c3cfa615fc413cc9af3379f491b963f3b586a`.

Functionally qualified on 2026-11-22: all five live tests and the shared validator passed.
Peak sampled host RAM was **50.85%** (61.88 GiB of 121.69 GiB), with zero swap
use. The service was stopped and removed after validation, and no GPU compute
process remained. These were sequential checks with short prompts.

DSpark was subsequently qualified with the same five live checks and benchmarked
against native decoding. The recipe now defaults to DSpark; the measured
comparison and its tradeoffs are recorded below.

Use the dedicated Inkling runtime: the
[official SGLang recipe](https://docs.sglang.io/cookbook/autoregressive/ThinkingMachines/Inkling-2-Mini)
states that support is not yet in a released SGLang version. Other model packs'
images are not substitutes. Dockerfile, Compose, and the manifest pin the tested
image to digest `sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`.
It contains SGLang `0.0.0.dev1+g03fde9cc3.d20261120`, Python 3.12.16,
PyTorch 2.14.1+cu130, Transformers 5.19.0, and FlashInfer 0.7.4.

```bash
HF_HUB_DISABLE_IMPLICIT_TOKEN=1 uv run --python 3.12 scripts/download_hf_model.py \
  --repo-id thinkingmachines/Inkling-2-Mini \
  --revision b85c3cfa615fc413cc9af3379f491b963f3b586a --max-workers 2
uv run infer deploy inkling-2-mini --engine sglang --target dgx-spark
# Wait for /health to succeed before validation.
uv run infer validate inkling-2-mini --engine sglang --target dgx-spark --timeout 240
uv run infer stop inkling-2-mini --engine sglang --target dgx-spark
```

The API binds to `127.0.0.1:30000/v1`, with served model name
`inkling-2-mini`. Copy the target's `.env.example` to `.env` to configure it.
Anonymous download avoids an expired cached login for this public model.

## Memory and validation scope

The initial configuration uses the upstream Spark recipe's FA4 attention,
TP1/EP1, BF16 activations, page size 128, `MAX_JOBS=4`, and static memory fraction
0.45. Repository choices bound context to 32,768 tokens, admission and decode
graphs to four requests, prefill graph capture to four tokens, and chunked
prefill to 2,048 tokens. Qualification used eager prefill for the larger prompts
and captured decode graphs. This image requires separate
`--cuda-graph-max-bs-decode` and `--cuda-graph-max-bs-prefill` flags; the older
`--cuda-graph-max-bs` is ambiguous. The upstream full prefill graph backend is
retained. The recipe now defaults to DSpark with eight draft tokens from the
checkpoint's bundled MTP weights and the four optimization switches in the
official Spark recipe. The main and draft revisions are pinned together.
Set `ENABLE_DSPARK=0` in the target environment to reproduce native decoding;
the native three loop passes remain unchanged. The initial qualification and
baseline below used native decoding.

The user's qualification limit is **less than 80% total host RAM**, including
startup and validation. GB10 shares CPU/GPU RAM; `--mem-fraction-static` is not
a total host RAM limit. Compose additionally caps cgroup memory at 80 GiB,
disables extra swap allowance, and disables automatic restarts. GPU allocations
can escape cgroup accounting: monitor `(MemTotal - MemAvailable) / MemTotal`
on the host and stop the service at 75%, leaving headroom below 80%. These
defaults assume a 128 GB Spark with sufficient free memory and require host
monitoring for the total RAM constraint.

The live tests are opt-in and cover readiness/model identity, exact text output,
streaming, a deterministic red PNG, and parsed tool arguments:

```bash
INKLING_SERVICE_TESTS=1 uv run pytest -q \
  models/inkling-2-mini/sglang/targets/dgx-spark/tests/test_service.py
```

They use minimal reasoning effort and capped output. These are functional
checks; performance is measured separately with AIPerf below. New performance
experiments must follow [benchmarking rules](../../docs/BENCHMARKING.md).
See the [experiment journal](../../docs/experiments/inkling-2-mini/sglang/dgx-spark/README.md)
for the observed runtime, results, resource usage, and shutdown evidence.

## AIPerf performance baseline

The [2026-11-22 report](../../docs/reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-aiperf-baseline.md)
records three 64-request trials at each concurrency, approximately 527 actual
prompt tokens and 128 output tokens, streaming, minimal reasoning effort, and
radix caching disabled. Mean aggregate output throughput was **36.64, 57.37,
and 86.45 tokens/s** at concurrency **1, 2, and 4**, respectively. All 576
measured requests succeeded. Peak sampled host RAM across the benchmark rounds
was **51.80%** (63.04 GiB), with zero swap use. All services were stopped afterward.

The target-local [`benchmark-aiperf.py`](sglang/targets/dgx-spark/benchmark-aiperf.py)
runs the AIPerf protocol against an already-ready server with metrics enabled
and radix caching disabled. It preserves raw inputs/responses, verifies cache
and token counters, checks mean temperature/power stationarity during warmup,
and reports trial variability. Service startup, the host RAM watchdog, and
shutdown are owned by the external controller retained with the report's raw
artifacts; the benchmark client does not manage service lifetime.

The runtime's generic FLOP estimator omits top-8 expert multiplicity. Its counters
are incomplete model-work estimates and must not be treated as hardware TFLOPS
or MFU. The report records this limitation, energy-unit checks, per-trial results,
and the preserved preliminary/thermal-diagnostic rounds.

## DSpark comparison

The [DSpark comparison report](../../docs/reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-dspark-comparison.md)
uses the same input hashes, sampling, output limits, cache state, and three
64-request trials per concurrency as the native baseline. DSpark with eight
draft tokens averaged **33.82, 51.37, and 77.29 tokens/s** at concurrency
**1, 2, and 4**: **7.7%, 10.5%, and 10.6% lower aggregate throughput** than
native decoding. TTFT improved at c2/c4, while full request latency increased
at all levels. These results apply to the measured synthetic short-text workload.

All 576 measured requests succeeded. Peak sampled host RAM was **47.48%**
(57.78 GiB), swap use remained zero, and the service was stopped and removed
immediately after the trials. Independent verification found no running
containers, no GPU compute processes, and port 30000 closed.

The requested DSpark configuration remains enabled by default with
`ENABLE_DSPARK=1`. Set `ENABLE_DSPARK=0` for the measured native configuration.
The bundled MTP weights use the same pinned checkpoint revision. DSpark's
automatic draft-state allocation and graph-size differences are retained in the
report; both configurations keep the same static fraction and admission limit.

The report's [online follow-up](../../docs/reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-dspark-comparison.md#online-follow-up-other-dgx-spark-results)
records faster community DSpark results and custom SGLang overlays. Those
published high-memory defaults exceed the user's 80% host RAM limit. The adapted
variant below has now been measured locally. Official guidance also recommends realistic
text for speculative decoding; the synthetic result above is workload-specific.

## Optimized DSpark variant

The target includes an opt-in image with the [knapcio v2.4 overlays](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/tree/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559),
pinned to commit `5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559`. Its Dockerfile
fetches the overlay tree and preserves upstream licenses/notices. All thirteen
packages and block verification are enabled, including the 2048-page packed-KV
side pool. Extension builds and serving dependencies stay inside Docker.

This variant retains this pack's checkpoint revision, 0.45 static fraction,
32K context and four-request admission limit. It does not adopt upstream's
0.80 fraction, 262K context, or newer checkpoint. Keep a host RAM watchdog
active during build, startup and traffic; stop at 75% to stay below 80%.

```bash
inkling_target=models/inkling-2-mini/sglang/targets/dgx-spark
docker compose -f "${inkling_target}/compose.yaml" \
  -f "${inkling_target}/compose.optimized.yaml" build
docker compose -f "${inkling_target}/compose.yaml" \
  -f "${inkling_target}/compose.optimized.yaml" up -d
# Wait for health and qualify APIs before benchmarking.
docker compose -f "${inkling_target}/compose.yaml" \
  -f "${inkling_target}/compose.optimized.yaml" down
```

The optimized entrypoint requires DSpark. The base Compose file continues to
select the stock image. The optimization code changes floating-point execution
and draft proposals; functional checks do not establish broad quality equivalence.

The [matched AIPerf report](../../docs/reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-optimized-dspark.md)
records **54.15, 73.45, and 105.58 output tokens/s** at concurrency **1, 2, and 4**,
respectively. These are **47.8%, 28.0%, and 22.1% above native decoding**, and
**60.1%, 43.0%, and 36.6% above stock DSpark**, using the existing three-trial,
64-request protocol with identical input hashes and no prompt-cache reuse.
TTFT and full request latency improved at every tested concurrency.

All 576 measured requests and five live service checks succeeded. Peak sampled
host RAM was **54.16% (65.91 GiB)**. The service was stopped and independently
verified absent from Docker/GPU processes, with port 30000 closed. Host swap
peaked at 0.289 MiB outside the container; container swap use/allowance were zero.

On the cold first benchmark-sized prompt, Triton compilation briefly stalled
health checks after initial readiness. The engine recovered without restart,
and all measured trials were clean after warmup. Compile representative prompt
shapes before latency-sensitive traffic; health on a short prompt is insufficient.
The source-default cap statistics interval (500 steps) is retained for diagnostics,
unlike upstream's standalone launcher, which disables it.
