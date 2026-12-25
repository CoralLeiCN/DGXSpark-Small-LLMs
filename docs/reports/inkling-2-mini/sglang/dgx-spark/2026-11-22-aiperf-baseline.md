# Inkling 2 Mini — SGLang / DGX Spark AIPerf baseline

Experiment date: **2026-11-22 (UTC)**. Evidence:
[RUN-0002](../../../../experiments/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline.md).

At this uncached text workload, aggregate output throughput increased from
**36.64 to 86.45 tokens/s**
between concurrency 1 and 4. Mean request latency increased from
**3.49 to 5.92 seconds**.
All **576 measured requests** across **nine successful trials** completed with
128 generated tokens each and zero cached prompt tokens. The service was
stopped and removed after measurement.

## Client results

Each row summarizes **three trials of 64 measured requests** (192 requests per
concurrency). Throughput is aggregate across all concurrent requests. Values
following ± are sample standard deviations across trial means; the 95% interval
uses Student's t with two degrees of freedom. These are descriptive exploratory
intervals, not proof of universal repeatability or reliable tail latency.

| Concurrency | Output tokens/s, mean ± SD | 95% interval, tokens/s | TTFT, ms, mean ± SD | Request latency, s, mean ± SD | Mean inter-token latency, ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36.640 ± 0.004 | 36.631–36.650 | 290.07 ± 0.48 | 3.4912 ± 0.0004 | 25.21 |
| 2 | 57.369 ± 0.161 | 56.969–57.770 | 489.87 ± 12.85 | 4.4605 ± 0.0125 | 31.27 |
| 4 | 86.451 ± 0.286 | 85.740–87.162 | 793.75 ± 0.33 | 5.9189 ± 0.0198 | 40.36 |

The input target was 512 synthetic tokens; actual server-counted prompt lengths
averaged **526.98–527.00 tokens**, including template overhead. Output length was
fixed at **128 tokens**, streaming, temperature zero, `ignore_eos=true`, and
native `reasoning_effort=minimal`. Generated-token counts include reasoning and
other tokens counted by the server. This is a throughput workload, not an
evaluation of answer quality, vision performance, or tool-call latency.

## Serving configuration and reproducibility

- Model: `thinkingmachines/Inkling-2-Mini`, revision
  `b85c3cfa615fc413cc9af3379f491b963f3b586a`, mixed NVFP4/MXFP8.
- Runtime image: `lmsysorg/sglang:inkling-2-mini` pinned at
  `sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`.
- SGLang `0.0.0.dev1+g03fde9cc3.d20261120`; Python 3.12.16;
  PyTorch 2.14.1+cu130; Transformers 5.19.0; FlashInfer 0.7.4; container CUDA 13.0.3.
- Hardware: one NVIDIA GB10, DGX Spark, aarch64, driver 580.178.04;
  121.6875 GiB OS-reported physical host RAM.
- Client: AIPerf **0.12.0**, isolated uv-managed **Python 3.12.12**, on the same
  host over `127.0.0.1:30000` and `/v1/chat/completions`.

The qualified serving bounds were retained: TP1/EP1, FA4, BF16 activations,
32K context, static memory fraction 0.45, admission four, page size 128,
chunked prefill 2,048, decode graph batch size four, and prefill graph capture
four tokens. Native three-pass looping remained enabled; DSpark was disabled.
This is a baseline of that configuration, not a maximum-performance tuning sweep.

Compared with functional qualification, metrics/MFU counters were enabled and
radix caching was explicitly disabled. Both prompt histogram count deltas were
72 per measured invocation (eight internal warmup plus 64 profiling requests),
and total-prompt/uncached-prompt token sums matched exactly. Thus the measured
phase also had zero cache reuse. Profiling-only timestamps exclude all warmup
from latency, throughput, and GPU/energy/FLOP analysis. Raw records confirm
warmup completion before profiling began.

Per-concurrency synthetic seeds were `42 + concurrency`, repeated across the
three trials. The generated input hash matched within each concurrency.
Warmup seeds were `1042 + concurrency`. Counts follow
[BENCHMARKING.md](../../../../BENCHMARKING.md): `max(64, 3*C)` resolves to 64 for
the three levels tested. The 64-request floor and thermal thresholds are
repository/experiment choices, not universal NVIDIA requirements.

## Warmup, retained trials, and provenance

The initial eight-request warmup left a 52–73°C temperature ramp during a
preliminary c1 trial. Two successful preliminary trials and an intentionally
cancelled invocation remain in the parent artifact directory; they are excluded
from the final averages.

Round 2 completed all three final c1 trials after a longer warmup, but its 3°C
instantaneous range gate rejected cyclic c2 temperature variation despite stable
mean temperature and power. The bounded warmup failure and service shutdown are
retained. Round 3 continued only c2/c4 with a stationarity definition declared
before its benchmark traffic. C1's completed data was revalidated against that
definition, then retained with explicit source provenance.

The final stationarity check uses the trailing 60 seconds (at least 55 seconds
coverage), split into six equal bins: temperature mean range ≤2°C, absolute
temperature slope ≤0.03°C/s, and power-bin-mean CV ≤10%. Instantaneous ranges
remain diagnostics. External warmup batches contain 64 requests, with a maximum
of three batches, plus eight separate AIPerf warmup-phase requests inside each
measured invocation to bridge client restart gaps. There is no adaptive stopping
or convergence claim for the three measured performance trials.

| Concurrency | Retained source | External warmup requests | Temperature-bin mean range | Power-bin mean CV |
| ---: | --- | ---: | ---: | ---: |
| 1 | round-2, revalidated | 128 | 0.43°C | 0.16% |
| 2 | round-3 | 64 | 1.50°C | 1.05% |
| 4 | round-3 | 64 | 0.75°C | 2.52% |

## GPU telemetry and estimate limitations

GPU telemetry below uses only profiling windows. Energy is the NVML cumulative
counter difference over retained in-phase samples; AIPerf reports the counter
in MJ, converted here to joules. Coverage shows the shortest retained energy
interval relative to its request phase. This is driver-reported GPU energy,
not whole-system energy at the wall socket.

| Concurrency | Mean GPU utilization | Mean NVML power, W | Observed temperature, °C | Mean NVML energy/trial, J | Minimum energy coverage | Generic estimated TFLOPS/GPU |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 95.88% | 35.39 | 66–72 | 7710.4 | 99.91% | 0.519 |
| 2 | 95.75% | 37.31 | 69–80 | 5219.4 | 99.77% | 0.813 |
| 4 | 95.60% | 38.54 | 67–75 | 3567.1 | 99.69% | 1.225 |

The FLOP numbers above are **incomplete generic model-work estimates**. Source
inspection shows 48 layer visits are counted, but the dense MLP formula omits
Inkling's top-8 expert multiplicity, routing, and loop gates. They underestimate
Inkling's model work and are not hardware TFLOPS or hardware MFU. Estimated byte
counters use BF16 dtype sizes rather than packed NVFP4/MXFP8 storage and do not
measure DRAM traffic; no bandwidth-utilization conclusion is drawn. The exact
estimator and AIPerf energy-unit source files are retained with the artifacts.
GB10 GPU memory usage/capacity fields were unavailable; host RAM was monitored
independently. NVML memory-activity percentages are not measured bandwidth.

## RAM and shutdown

Across 8,126 samples in 0.5-second monitor segments,
peak physical host usage was **51.80%**
(**63.04 GiB** of 121.69 GiB), at `2026-11-22T12:28:15.531813+00:00`. Swap use remained zero.
The 75% host stop threshold and the user's 80% ceiling were not reached.
Compose also retained its 80 GiB cgroup cap and no extra swap allowance.

The final controller completed measurements at **12:35:20Z**, then stopped and
removed its service and network by **12:35:24Z** (shutdown exit 0). Independent
verification at `2026-11-22T12:36:06.434763+00:00` found no running containers,
no GPU compute processes, and connection refused on port 30000.

## Trial results and raw evidence

| Concurrency | Trial | Source round | Output tokens/s | TTFT, ms | Request latency, s |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 1 | round-2 | 36.640 | 290.35 | 3.4911 |
| 1 | 2 | round-2 | 36.644 | 289.52 | 3.4908 |
| 1 | 3 | round-2 | 36.636 | 290.35 | 3.4916 |
| 2 | 1 | round-3 | 57.511 | 476.04 | 4.4495 |
| 2 | 2 | round-3 | 57.194 | 501.43 | 4.4741 |
| 2 | 3 | round-3 | 57.402 | 492.16 | 4.4580 |
| 4 | 1 | round-3 | 86.777 | 793.45 | 5.8963 |
| 4 | 2 | round-3 | 86.336 | 794.10 | 5.9266 |
| 4 | 3 | round-3 | 86.241 | 793.71 | 5.9337 |

Artifact root: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline`.
The [aggregate JSON](/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline/baseline-summary.json),
[merged trials](/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline/baseline-trials.json), and
[RAM/shutdown verification](/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline/final-verification.json) retain the values
behind this report. Each source round contains its actual controller/runner,
protocol, exact AIPerf commands, UTC/exit records, raw requests/responses, inputs,
per-request exports, engine metrics, GPU telemetry, and server/shutdown logs.
`source-manifest.json` records the archived source hashes; `estimator-review.json`
and `estimator-source/` document the model-work and energy-unit checks.

The reusable [benchmark client](../../../../../models/inkling-2-mini/sglang/targets/dgx-spark/benchmark-aiperf.py)
performs the protocol and automatic preflight checks against an already-ready
service. Service lifetime and the host RAM guard belong to the retained external
controller. Use a fresh artifact directory for any new experiment.
