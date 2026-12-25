# 2026-11-22T19:47:07Z — Optimized DSpark versus saved AIPerf baselines

Run ID: `RUN-0004`

- Status: workaround — comparison complete; cold-shape compilation requires warmup
- Phase: build / qualification / benchmark / analysis / shutdown complete
- Related turns: [Native RUN-0002](2026-11-22T11-23-50Z-aiperf-baseline.md), [Stock DSpark RUN-0003](2026-11-22T17-46-04Z-dspark-comparison.md)
- Repo revision: `b41c654715a2e4391ea040a27c1bcd0edd07c9e9`, with uncommitted Inkling pack and optimized recipe changes
- Host: DGX Spark, GB10, aarch64, driver 580.178.04, 121.6875 GiB physical shared RAM
- Base image: `lmsysorg/sglang:inkling-2-mini@sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`
- Runtime: SGLang `0.0.0.dev1+g03fde9cc3.d20261120`, Python 3.12.16, PyTorch 2.14.1+cu130, Transformers 5.19.0, FlashInfer 0.7.4
- Model/tokenizer/MTP: `thinkingmachines/Inkling-2-Mini@b85c3cfa615fc413cc9af3379f491b963f3b586a`
- Optimizations: [knapcio v2.4](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/tree/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559), all thirteen overlay packages, pinned commit `5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559`
- Artifacts: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T19-47-07Z-optimized-dspark/`

## Declared protocol

The user requested the optimized SGLang DSpark recipe on the existing experiment
settings. Compare with both saved native and stock DSpark baselines. Preserve
the benchmark client, model/tokenizer revision, exact generated inputs and seeds,
streaming, minimal reasoning, temperature zero, `ignore_eos=true`, synthetic
512-token prompt target, and fixed 128 output tokens. This retains the earlier
Shakespeare-excerpt workload; no natural-text workload substitution is made.

At client concurrency 1, 2, and 4, run three trials of
`max(64,3*C)=64` measured requests: 576 total. Keep eight internal warmup requests
per measured invocation, excluded from profiling metrics. Use measured seed
`42+C` and thermal seed `1042+C`. Verify every measured input hash against both
baselines and zero prompt reuse from total/uncached histogram deltas (72 counts
and equal token sums). AIPerf 0.12.0 remains in its isolated uv Python 3.12 client
environment on the same host. Fixed trials; no convergence claim.

Use the same telemetry preflight (four profiling plus two warmup requests) and
thermal stationarity rule as RUN-0003: up to three warmup batches starting at
64 requests; double the next batch only if coverage is under 55 seconds. Require
a trailing 60-second window, at least 55 seconds coverage, six equal time bins,
temperature-mean range at most 2°C, absolute slope at most 0.03°C/s, and power-mean
CV at most 10%. These thresholds and the 64-request floor are repository choices,
not NVIDIA requirements. Preserve every rejected warmup window.

Keep static memory fraction 0.45, context 32768, effective admission four,
decode graph maximum four, prefill graph four tokens, chunked prefill 2048,
FA4, TP1/EP1, BF16 activations/KV, page 128, multimodal enabled, metrics/MFU
counters enabled, and radix cache disabled. Native three loop passes remain.
The optimized image adds all upstream v2.4 levers and block verification,
retaining the upstream 2048-page packed-KV side pool. Upstream's larger memory
fraction, context and model revision are not adopted. This is a complete
configuration comparison, not an isolated kernel ablation.

The overlay's source-default verification statistics interval (500 steps) is
retained for diagnostics; upstream's standalone launcher sets it to zero.
This additional logging/statistics overhead is part of the tested configuration.

The optimized Dockerfile fetches only the pinned upstream overlay tree, preserving
its licenses/notices, and uses the same base image. Model dependencies and JIT
compilation stay inside Docker. A separate Compose override and image preserve
the qualified stock recipe. Inspect startup logs and PID 1's whitelisted overlay
environment before timed traffic; run the same shared validator and five live
service checks first. Preserve exact executed sources, commands, resolved
arguments, HTTP records, GPU/server metrics, acceptance, and source hashes.

## RAM and lifecycle

The idle preflight at 19:43:58Z found no running containers and a GB10 at 37°C,
5.04 W, with approximately 2.8% host RAM in use. Sample physical host usage
`(MemTotal-MemAvailable)/MemTotal` every 0.5 seconds throughout build/startup,
qualification and benchmarking; stop the owned service at 75%, below the user's
80% ceiling. Retain the 80 GiB cgroup cap, no extra swap allowance, no restart,
and a three-hour controller deadline. Always remove the service in `finally`,
including failures; independently verify Docker, GPU processes and port 30000.
GB10 NVML memory fields are unsupported. Generic FLOP/byte counters are retained
as incomplete model-work estimates, not hardware MFU or DRAM bandwidth.

## Commands and artifacts

`comparison-plan.json` and the reviewed upstream source tree were archived before
the build. The external `controller.py` uses project `inkling-opt-0e10` with:

```bash
INFERPACK_ENABLE_METRICS=1 ENABLE_DSPARK=1 SGLANG_EXTRA_ARGS=--disable-radix-cache \
  docker compose -p inkling-opt-0e10 \
  -f models/inkling-2-mini/sglang/targets/dgx-spark/compose.yaml \
  -f models/inkling-2-mini/sglang/targets/dgx-spark/compose.optimized.yaml build
```

It starts the service, waits for readiness, qualifies the APIs, then invokes the
unchanged target-local `benchmark-aiperf.py` with `uv run --no-sync python` and
a new external `benchmark/` directory. The controller itself runs through
`uv run --no-project --python 3.12 python`. Exact AIPerf commands and phase
boundaries are retained per invocation. The pre-client barrier permits source
and resolved-configuration verification before benchmark traffic.

## Outcome

Build succeeded; all five live service tests passed in 11.86 seconds and the
shared validator passed. The source/activation barrier verified all thirteen
packages in logs, 202 image source files against the pinned checkout, matching
model revisions and admission bounds, and a byte-identical benchmark runner to
RUN-0003. Existing launcher/container checks passed (63 tests).

### Cold first-prompt compilation and temporary health failure

The first two-request AIPerf preflight warmup exposed on-demand Triton
specializations for its 532-token prompt, beyond the short qualification prompts.
At 19:57:40Z the engine logged:

```text
Health check failed. Server couldn't get a response from detokenizer for last 20 seconds.
Triton kernel '_loop_stats_kernel' took 6.47 s to compile after serving started.
Serving-time compilation can stall the engine; pre-compile it during engine init.
```

The exact AIPerf command is in `benchmark/preflight/command.txt`; it used the
declared four profiling requests plus two separate warmup requests. Logs show
multiple `_loop_stats_kernel` and `_resnorm_kernel` compilations, followed by
the first 532-token prefill at 19:58:16Z and successful HTTP 200 responses. The
second identical-shape prefill completed without that compilation delay. This
is evidence of cold shape compilation, not an inferred GPU-memory failure.
The serving container's swap use and swap allowance were both zero; host swap
outside its cgroup reached 303,104 bytes while RAM remained below 55%.

Warmup is the operational mitigation in this experiment: compilation traffic
is excluded from headline measurements, and thermal stabilization still must
pass before measured trials. Preserve the temporary health failure and full
timestamped logs. A future serving recipe should prime representative prompt
shapes before declaring readiness for latency-sensitive traffic. No server
configuration or measured request budget was changed in response.

### Measured outcome and verification

Image `dgxspark/inkling-2-mini-sglang:0.3.0-optimized` built as
`sha256:82b1aa113b7891282dc041d69c833feca0b1b436f311b5a654d52e7708079caf`.
The main KV pool resolved to 582,016 tokens versus 643,712 for stock DSpark and
949,248 for native; the additional packed side pool uses about 6.07 GiB.
All pools exceed this workload's requirements. Requested and effective admission
remained four. No runtime flag or measured workload was changed during the run.

The export preflight passed after cold compilation. C1's first thermal batch was
still warming (2.103°C range of temperature means, slope 0.03540°C/s); it remained
excluded. The second batch passed with 0.679°C range, slope 0.01338°C/s and 0.17%
power-mean CV. C2 and c4 passed their first batches: temperature-mean ranges
0.697/1.036°C, power-mean CV 0.23%/0.49%. All batches used 64 requests; the
declared coverage extension was unnecessary.

All nine trials / 576 measured requests succeeded. Each trial retained its eight
separate warmup requests, 64 HTTP 200 profiling records, fixed 128 output tokens,
and a non-overlapping warmup/profiling boundary. Input hashes, actual prompt-token
means, sampling and request counts matched both saved baselines. Each invocation's
two histogram counts increased by 72 and token sums matched: zero prompt reuse.

| Concurrency | Native tokens/s | Stock DSpark tokens/s | Optimized tokens/s | Optimized sample SD | Gain vs native | Gain vs stock DSpark |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36.640 | 33.816 | 54.151 | 0.201 | +47.79% | +60.13% |
| 2 | 57.369 | 51.373 | 73.448 | 0.103 | +28.03% | +42.97% |
| 4 | 86.451 | 77.290 | 105.577 | 0.199 | +22.12% | +36.60% |

Mean TTFT was 252.97/332.56/432.76 ms; full request latency was
2.3613/3.4486/4.7866 seconds at c1/c2/c4, better than both baselines. The
[final report](../../../../reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-optimized-dspark.md)
retains individual trials, sample standard deviations, descriptive 95% t intervals,
thermal windows, GPU power/temperature/utilization and NVML energy.

Sampled engine acceptance length was 2.003/1.940/1.996 outputs per step,
slightly below stock DSpark, despite higher throughput. Wholly contained
500-step overlay-log intervals reported useful live widths of
3.009/2.901/2.958 rows, including the anchor/bonus slot; the physical block stayed
eight positions, with dead rows masked/remapped. These rounded periodic aggregates
cover part of the profiling phases (10,500/11,633/7,798 request-steps), not the
whole-run exact width. They support the interpretation that cheaper verification
can improve throughput without higher acceptance; this is not a local per-kernel
ablation. Generic FLOP/byte counters do not account for these transformations
and remain incomplete estimates rather than hardware MFU/bandwidth evidence.

Peak sampled host RAM was **70,771,294,208 bytes = 65.9109 GiB = 54.1641%**
at **19:51:22.437330Z**, across 4,739 samples at 0.5-second intervals. The
75% watchdog and 80% user ceiling were never reached. Maximum host swap was
303,104 bytes (0.289 MiB); container qualification confirmed both swap use and
swap allowance were zero. The host allocation remained small and outside the
serving cgroup; no global swap or memory configuration was changed.

Measurement completed at **20:27:22Z**. The controller removed the container and
network with shutdown exit 0 by **20:27:27Z**. The timestamped log follower also
exited 0. Independent verification at **20:27:46Z** found no running containers,
no GPU compute processes and connection refused on port 30000. RAM returned to
approximately 2.9%. No measured request failed and no further health failure
appeared after the initial cold compilation.

`optimized-trials.json`, `optimized-summary.json`, `comparison.json`,
`overlay-cap-analysis.json`, `matched-configuration.json`,
`resolved-configuration-differences.json`, `metric-accounting-review.json` and
`final-verification.json` preserve results and interpretation. `upstream-overlay/`,
`executed-source/`, source hashes, resolved environment/arguments, cgroup limits,
all raw AIPerf records and server/GPU exports remain in the artifact directory.
The native and stock DSpark evidence remains unchanged.

## Lesson

Verification cost matters alongside accepted tokens per step. A pinned stack
can improve throughput with fewer accepted tokens by reducing useful verify work
and using different kernels. Preserve matched inputs, cache counters and fixed
request budgets; separate the full configuration result from individual causal
claims. Health readiness on short prompts does not guarantee that larger prompt
shapes are compiled. Warm representative shapes before latency-sensitive traffic
and retain cold health stalls as evidence.

## Next step

None for the requested comparison. The optimized image is available through the
target's explicit Compose override. Cold-shape precompilation at engine startup
and broader quality evaluation remain outside this benchmark; warmup is the
confirmed operational workaround for the observed initial health stall.
