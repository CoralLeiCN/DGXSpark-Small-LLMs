# Optimized SGLang DSpark on DGX Spark: matched AIPerf comparison

This experiment compares the pinned knapcio v2.4 optimization stack with the
saved [native baseline](2026-11-22-aiperf-baseline.md) and
[stock DSpark run](2026-11-22-dspark-comparison.md). All use the existing AIPerf
workload and bounds. Each row averages three trials of 64 measured requests.

| Client concurrency | Native tokens/s | Stock DSpark tokens/s | Optimized tokens/s | Change vs native | Change vs stock DSpark |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36.640 | 33.816 | 54.151 | +47.79% | +60.13% |
| 2 | 57.369 | 51.373 | 73.448 | +28.03% | +42.97% |
| 4 | 86.451 | 77.290 | 105.577 | +22.12% | +36.60% |

The optimized configuration delivered higher throughput than both saved
baselines at every tested concurrency while retaining the requested RAM bounds.

These are measured end-to-end aggregate output tokens/s. The community recipe's
published decode-only geometric means use different prompts and aggregation and
are not a matched comparison against this table. This run uses one GB10; saved
baselines were collected earlier that day, rather than randomized/interleaved.

## What changed and what matched

The [upstream overlay tree](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/tree/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559/overlay)
is pinned to `5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559` (v2.4). All thirteen
packages are enabled: verification caps, draft-byte reductions, target kernel
choices, MoE tiles, scale codes, packed projections, prefill optimizations,
prefill fusion, packed wider GEMMs, certified greedy LM head, fused attention,
verify attention, and packed global KV. Block verification is enabled. The
upstream 2048-page packed-KV side pool is retained. Licenses/notices and exact
source hashes are preserved in the image and external artifacts.

Unlike the upstream launcher's 0.80 memory fraction, 262K context and different
checkpoint revision, this run keeps our 0.45 static fraction, 32768-token context,
four-request effective admission, decode graphs up to four requests, prefill
graph four tokens, chunked prefill 2048, and the existing checkpoint. This is a
complete optimized configuration comparison, not a per-overlay ablation.
The overlay's source-default verification statistics interval (500 steps) is
retained; upstream's launcher disables these statistics. Its overhead is part
of the measured configuration. The four official SGLang DSpark optimization
switches remain enabled.

- Hardware: NVIDIA GB10 / DGX Spark, aarch64, driver 580.178.04,
  121.6875 GiB physical shared RAM.
- Same base image digest:
  `sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`.
  SGLang `0.0.0.dev1+g03fde9cc3.d20261120`, Python 3.12.16,
  Torch 2.14.1+cu130, Transformers 5.19.0, FlashInfer 0.7.4.
- Main/draft/tokenizer revision:
  `thinkingmachines/Inkling-2-Mini@b85c3cfa615fc413cc9af3379f491b963f3b586a`.
  Native three loop passes, no loop-cache sharing; FA4, TP1/EP1, BF16
  activations and configured KV dtype, page 128, multimodal enabled. The optimized
  overlay additionally uses its packed global-KV side pool; physical KV storage
  therefore differs from the stock configurations.
- AIPerf 0.12.0 on the same host in isolated uv Python 3.12.12. The executed
  benchmark client is byte-identical to RUN-0003's client.
- Client concurrency 1/2/4; `max(64,3*C)=64` measured requests, three fixed
  trials each, with eight separate warmup requests per trial. Total 576
  measured requests. No adaptive convergence claim.
- Same Shakespeare-excerpt synthetic inputs, 512-token target (about 527
  actual prompt tokens), fixed 128 generated tokens, streaming, minimal
  reasoning, temperature zero, `ignore_eos=true`, seeds `42+C`.
  Every trial's input hash matches both baselines.
- Radix cache disabled, metrics/MFU counters enabled. Both prompt histogram
  counts increase by 72 per measured invocation, with matching total/uncached
  sums: zero prompt reuse. Raw records verify all measured HTTP 200 responses
  and separation of warmup completion from profiling start.
- Same four-request export preflight with two warmup requests, then up to three
  thermal batches starting at 64 requests per concurrency. Double the next
  batch only if window coverage is below 55 seconds. Accept a trailing
  60-second window with six equal time bins, temperature-mean range <=2°C,
  absolute slope <=0.03°C/s, and power-mean CV <=10%. These are repository
  choices under [BENCHMARKING.md](../../../../BENCHMARKING.md).

The shared validator and all five live API checks passed before measurement:
readiness/identity, exact text, streaming, image, and tool round trip. Existing
launcher/container checks also passed (63 tests). This is functional smoke
coverage, not a broad quality-equivalence claim for the custom kernels.

The first benchmark-sized preflight warmup prompt triggered on-demand Triton
compilation and a temporary health-check failure after initial readiness. The
engine recovered without restart and completed the request; the next identical
shape avoided that cold delay. These preflight/warmup requests are excluded
from headline measurements. The journal and timestamped logs retain the event;
API readiness alone does not establish that all prompt shapes are compiled.

## Variability and latency

Descriptive 95% Student-t intervals use three trial means (df=2). This sample
budget does not establish strong tail-latency or rare-failure conclusions.

| Concurrency | Mode | Mean tokens/s | Sample SD | 95% interval | TTFT, ms | Request latency, s | ITL, ms |
| ---: | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 1 | Native | 36.640 | 0.004 | 36.631–36.650 | 290.07 | 3.4912 | 25.206 |
| 1 | Stock DSpark | 33.816 | 0.045 | 33.705–33.927 | 322.20 | 3.7827 | 27.248 |
| 1 | Optimized | 54.151 | 0.201 | 53.652–54.650 | 252.97 | 2.3613 | 16.601 |
| 2 | Native | 57.369 | 0.161 | 56.969–57.770 | 489.87 | 4.4605 | 31.265 |
| 2 | Stock DSpark | 51.373 | 0.014 | 51.338–51.409 | 435.36 | 4.9523 | 35.566 |
| 2 | Optimized | 73.448 | 0.103 | 73.192–73.705 | 332.56 | 3.4486 | 24.536 |
| 4 | Native | 86.451 | 0.286 | 85.740–87.162 | 793.75 | 5.9189 | 40.355 |
| 4 | Stock DSpark | 77.290 | 0.799 | 75.306–79.275 | 589.28 | 6.4999 | 46.540 |
| 4 | Optimized | 105.577 | 0.199 | 105.081–106.072 | 432.76 | 4.7866 | 34.282 |

| Concurrency | Optimized trial | Tokens/s | TTFT, ms | Request latency, s |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 54.252 | 252.69 | 2.3569 |
| 1 | 2 | 53.920 | 253.99 | 2.3714 |
| 1 | 3 | 54.281 | 252.24 | 2.3556 |
| 2 | 1 | 73.373 | 334.63 | 3.4522 |
| 2 | 2 | 73.566 | 330.28 | 3.4429 |
| 2 | 3 | 73.406 | 332.77 | 3.4506 |
| 4 | 1 | 105.387 | 432.86 | 4.7924 |
| 4 | 2 | 105.558 | 422.88 | 4.7817 |
| 4 | 3 | 105.785 | 442.54 | 4.7857 |

## Thermal warmup and acceptance

| Batch | Requests | Window, s | Temperature-mean range, °C | Slope, °C/s | Power-mean CV | Passed |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| c1-thermal-warmup-1 | 64 | 59.54 | 2.103 | 0.03540 | 0.52% | False |
| c1-thermal-warmup-2 | 64 | 59.43 | 0.679 | 0.01338 | 0.17% | True |
| c2-thermal-warmup-1 | 64 | 59.55 | 0.697 | 0.01139 | 0.23% | True |
| c4-thermal-warmup-1 | 64 | 59.65 | 1.036 | 0.01319 | 0.49% | True |

| Concurrency | Sampled accepted outputs/step | Sampled draft acceptance | Configured block size |
| ---: | ---: | ---: | ---: |
| 1 | 2.003 | 14.33% | 8 |
| 2 | 1.940 | 13.42% | 8 |
| 4 | 1.996 | 14.23% | 8 |

These are time-sampled periodic engine gauges, not global forward-weighted
ratios. Accepted length includes bonus output. The rate denominator uses seven
draft proposals per configured eight-token block. The overlay independently
caps useful verification rows; the configured block size is not the realized
live width. Raw cap/acceptance gauges, verification counters and overlay logs
are retained; zero stock cap gauges do not prove the overlay cap is inactive.

| Concurrency | Useful live rows, logged intervals | Request-steps covered | Contained log intervals |
| ---: | ---: | ---: | ---: |
| 1 | 3.009 | 10500 | 21 |
| 2 | 2.901 | 11633 | 12 |
| 4 | 2.958 | 7798 | 4 |

Useful width comes from rounded overlay log aggregates weighted by request-steps.
Only intervals whose preceding and current log timestamps both lie inside a
profiling phase are included. Coverage is partial; this is not an exact whole-run
mean. Live rows include the anchor/bonus slot; physical blocks remain eight
positions, with dead rows masked/remapped by the verification policy.

## GPU telemetry and accounting limits

| Concurrency | Mode | GPU utilization | Power, W | Temperature, °C | NVML energy/trial, J | Minimum energy coverage | Generic estimated TFLOPS/GPU |
| ---: | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 1 | Native | 95.88% | 35.39 | 66–72 | 7710.4 | 99.91% | 0.519 |
| 1 | Stock DSpark | 95.73% | 38.96 | 71–78 | 9214.3 | 99.88% | 0.474 |
| 1 | Optimized | 95.64% | 44.04 | 72–78 | 6487.6 | 99.79% | 0.760 |
| 2 | Native | 95.75% | 37.31 | 69–80 | 5219.4 | 99.77% | 0.813 |
| 2 | Stock DSpark | 95.99% | 41.97 | 73–79 | 6533.7 | 99.80% | 0.721 |
| 2 | Optimized | 95.91% | 46.54 | 75–80 | 5050.4 | 99.77% | 1.031 |
| 4 | Native | 95.60% | 38.54 | 67–75 | 3567.1 | 99.69% | 1.225 |
| 4 | Stock DSpark | 96.00% | 46.13 | 74–81 | 4777.8 | 99.74% | 1.085 |
| 4 | Optimized | 95.91% | 46.35 | 75–81 | 3506.7 | 99.65% | 1.484 |

GPU telemetry is restricted to profiling intervals. NVML energy deltas are
converted from AIPerf's MJ counter to J; they are not whole-system wall energy.
GB10 GPU memory fields are unsupported; host physical RAM is monitored separately.
Generic FLOPs are counter deltas / elapsed seconds / 1e12. The estimator omits
top-8 MoE multiplicity, routing, gates, draft work and rejected verification
positions; it also does not model overlay cap masking, packed representations
or changed proposal work. These are incomplete model-work estimates, not
hardware TFLOPS/MFU. Byte estimates and NVML activity do not measure DRAM traffic
or bandwidth utilization.

## RAM, shutdown, and reproduction

Peak host RAM was **54.16% (65.91 GiB)** at `2026-11-22T19:51:22.437330+00:00`, across 4,739 samples at 0.5-second intervals. Maximum observed host swap was 303,104 bytes (0.289 MiB). The 75% watchdog and user's 80% ceiling were never reached. Compose retained its 80 GiB cgroup cap, no additional swap allowance, and no restart.

Container qualification confirmed `memory.swap.current=0` and `memory.swap.max=0`; the small host swap allocation was outside its cgroup.

The controller completed shutdown with exit 0 by `2026-11-22T20:27:27.965196+00:00`. Independent verification at `2026-11-22T20:27:46.869237+00:00` found no running Docker containers, no GPU compute processes, and connection refused on port 30000.

The optimized image is opt-in through `compose.optimized.yaml` alongside the
existing `compose.yaml`. See the model README for commands. The benchmark client
requires a ready server and does not own its lifetime; the preserved external
controller owns the host RAM watchdog, qualification, and unconditional cleanup.

Raw artifacts: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T19-47-07Z-optimized-dspark/`. Exact launch/benchmark sources, the pinned upstream overlay tree, source hashes, resolved environment/arguments, all commands and raw request/telemetry exports are preserved. `optimized-trials.json`, `optimized-summary.json`, `comparison.json`, `matched-configuration.json`, `resolved-configuration-differences.json` and `final-verification.json` preserve analysis and cleanup evidence. Earlier experiment artifacts are unchanged.

The [RUN-0004 journal](../../../../experiments/inkling-2-mini/sglang/dgx-spark/2026-11-22T19-47-07Z-optimized-dspark.md)
records the bounded experiment and any startup/qualification exceptions.
