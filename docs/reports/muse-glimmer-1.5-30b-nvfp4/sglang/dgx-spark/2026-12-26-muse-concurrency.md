# Muse Glimmer 1.5 30B NVFP4 on one DGX Spark

**December 26, 2026 · SGLang · streaming text · 190 input and 128 output tokens**

For this workload, start with **8 concurrent clients** for interactive use
or **16** if a longer first-token wait is acceptable. The move from 8 to 16
raised total output by 69%, from 105.26 to 177.99 tok/s. The lowest observed
decode rate fell from 13.20 to 11.38 tok/s and median time to first token
increased from 1.25 to 2.77 seconds. For faster starts, C4 completed the
same responses in a median of 8.95 seconds, with the first token at 0.56 seconds.

These are client load levels against a 64-slot server. No latency or
minimum-speed target was set. The results are exploratory.

## Throughput and individual experience

![Throughput as concurrency doubles, and the slowest observed decode speed against throughput](2026-12-26-muse-tradeoff.svg)

| C | Requests | Min tok/s/user | Mean tok/s/user | Total tok/s | First token median / max s | Full response median / max s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 192 | 15.07 | 15.13 | 14.93 | 0.177 / 0.217 | 8.572 / 8.616 |
| 2 | 192 | 14.77 | 15.09 | 29.58 | 0.270 / 0.403 | 8.642 / 8.774 |
| 4 | 192 | 14.25 | 14.99 | 57.07 | 0.562 / 0.936 | 8.947 / 9.302 |
| 8 | 192 | 13.20 | 14.81 | 105.26 | 1.251 / 1.443 | 9.711 / 9.872 |
| 16 | 192 | 11.38 | 14.06 | 177.99 | 2.774 / 2.853 | 11.519 / 11.579 |
| 32 | 288 | 8.62 | 12.97 | 269.41 | 5.983 / 6.074 | 15.197 / 15.293 |
| 64 | 576 | 5.81 | 10.68 | 370.87 | 10.191 / 11.842 | 22.044 / 22.286 |

C32 and C64 are capacity-oriented options. Doubling from 32 to 64 added
38% throughput but cost the slowest observed stream 2.82 tok/s. Median
completion time rose from 15.20 to 22.04 seconds. This sweep ends at 64,
so the last point cannot establish the hardware's maximum capacity.
Each request produced the same number of tokens. What changed was the rate
at which each user received them.

## What a slow stream looks like

A request can receive its first token and then stall while the scheduler
processes other prompts. At C16, the log includes prefill groups of one
and then 15. At C64 it shows 8,192-token prefill chunks and pending inputs.
The longest observed first-to-second token gap reached 11.53 seconds.
The maximum gap, longest queue and slowest average can come from different
requests. Engine queue time covers only one part of the client wait.

| C | Queue median ms | Queue max ms | Longest first→second token gap s | Trial minima tok/s/user | Trial totals tok/s | Total SD | Total 95% interval |
| ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| 1 | 0.23 | 6.40 | 0.070 | 15.076, 15.080, 15.067 | 14.930, 14.936, 14.931 | 0.003 | 14.92–14.94 |
| 2 | 0.24 | 0.44 | 0.236 | 14.971, 14.915, 14.774 | 29.744, 29.617, 29.369 | 0.190 | 29.10–30.05 |
| 4 | 0.40 | 0.69 | 0.410 | 14.561, 14.564, 14.254 | 57.214, 57.117, 56.889 | 0.167 | 56.66–57.49 |
| 8 | 0.55 | 0.80 | 1.260 | 13.204, 13.645, 13.406 | 105.505, 105.277, 104.988 | 0.259 | 104.61–105.90 |
| 16 | 0.79 | 1.57 | 2.529 | 11.382, 11.450, 12.297 | 177.974, 177.873, 178.121 | 0.125 | 177.68–178.30 |
| 32 | 1.56 | 2.35 | 5.599 | 8.638, 8.624, 8.657 | 270.203, 269.201, 268.816 | 0.716 | 267.63–271.18 |
| 64 | 3.52 | 5778.41 | 11.531 | 5.901, 5.807, 5.840 | 372.008, 369.866, 370.738 | 1.077 | 368.20–373.55 |

## Does raising server admission help?

The [eight-slot control](../../../../experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T03-57-37Z-admission8-control.md)
matched the 64-slot run at C8 and C16 with the same client and effective
prefill size. SGLang automatically captured decode graphs through batch 8
for the control and batch 64 for the main run. At C8 the throughput
difference was only 1.45%. At C16,
raising the server limit from eight to 64 increased throughput by 76.55%
and cut median response time by 43.29%. Its lowest decode rate fell by
15.62%. Median engine queue time fell from 9.68 s to 0.79 ms.
This is why choosing by decode rate alone can favor a configuration that
makes users wait much longer. Only 16 clients were offered in that comparison.
It does not establish that all 64 slots were required.

**Eight-slot results**

| C | Requests | Min tok/s/user | Mean tok/s/user | Total tok/s | First token median / max s | Full response median / max s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 192 | 13.29 | 14.57 | 103.75 | 1.237 / 1.377 | 9.859 / 9.971 |
| 16 | 192 | 13.49 | 14.66 | 100.82 | 11.697 / 11.862 | 20.311 / 20.600 |

| C | Queue median ms | Queue max ms | Longest first→second token gap s | Trial minima tok/s/user | Trial totals tok/s | Total SD | Total 95% interval |
| ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| 8 | 0.66 | 1.27 | 1.013 | 13.288, 13.553, 13.428 | 103.888, 103.871, 103.505 | 0.216 | 103.22–104.29 |
| 16 | 9678.68 | 9892.46 | 0.822 | 13.575, 13.542, 13.489 | 100.947, 101.229, 100.278 | 0.489 | 99.60–102.03 |

The original [RUN-0005](../../../../experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T01-24-28Z-streaming-output-speed.md)
measured 15.11 tok/s at C1 and 106.15 at C8. It kept health checks active,
had no Prometheus metrics and used a larger cache. The new sweep shows no
single-user acceleration over that historical observation. Its clear gain
is handling more simultaneous requests.

## Does a larger prefill chunk help?

At C64 only, [RUN-0008](../../../../experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T04-12-56Z-prefill16384.md)
doubled the chunk size to 16,384 tokens. With all other controls held
fixed, this produced the highest recorded mean, **376.99 tok/s**.
The slowest request averaged 5.94 tok/s. Compared with 8,192, throughput
rose 1.65% and median completion time improved by 0.36 s. Median first-token
time worsened by 1.10 s. Although the maximum queue time fell sharply, the
admitted prompt still needed processing.

| C | Requests | Min tok/s/user | Mean tok/s/user | Total tok/s | First token median / max s | Full response median / max s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 576 | 5.94 | 11.75 | 376.99 | 11.291 / 11.775 | 21.689 / 22.152 |

| C | Queue median ms | Queue max ms | Longest first→second token gap s | Trial minima tok/s/user | Trial totals tok/s | Total SD | Total 95% interval |
| ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| 64 | 4.08 | 7.77 | 11.092 | 5.957, 5.940, 5.960 | 379.994, 376.075, 374.901 | 2.667 | 370.37–383.61 |

Trial throughput declined from 379.99 to 374.90 tok/s, and its interval
overlaps the 8,192-token result. Retain 8,192 for the general recipe.
A throughput-sensitive batch service could try
`SGLANG_EXTRA_ARGS="--chunked-prefill-size 16384"`. Resolving a difference
this small calls for more trials under matched thermal conditions.

## GPU observations

The first seven rows use 64 slots and the default 8,192-token chunk.
The last three rows are the two controls, labeled by client count and
server settings. Temperature, power and utilization are NVML sample means.
Energy is the cumulative device-counter difference summed over measured
trials. Energy per output token accounts for unequal request counts.
Estimated TFLOPS/GPU uses the single GPU's positive SGLang FLOP counter
delta divided by the trial makespan in seconds and by 10¹². This is a
model-work estimate covering prefill and decode, independent of actual
hardware utilization. No draft model ran.

| Clients / setting | GPU % | °C | W | kJ | J/output token | Estimated TFLOPS/GPU by trial |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 95.9 | 84.1 | 45.5 | 74.51 | 3.032 | 1.76, 1.76, 1.76 |
| 2 | 95.9 | 80.2 | 45.1 | 37.25 | 1.516 | 3.51, 3.49, 3.46 |
| 4 | 95.8 | 76.5 | 45.4 | 19.42 | 0.790 | 6.75, 6.74, 6.71 |
| 8 | 95.9 | 79.0 | 47.8 | 11.09 | 0.451 | 12.44, 12.42, 12.38 |
| 16 | 96.0 | 81.2 | 54.8 | 7.52 | 0.306 | 20.99, 20.98, 21.01 |
| 32 | 96.0 | 83.5 | 60.3 | 8.17 | 0.222 | 31.87, 31.75, 31.71 |
| 64 | 95.9 | 86.2 | 65.1 | 12.87 | 0.175 | 43.88, 43.63, 43.73 |
| 8 / 8 slots | 95.9 | 79.8 | 47.1 | 11.11 | 0.452 | 12.25, 12.25, 12.21 |
| 16 / 8 slots | 96.0 | 79.6 | 47.6 | 11.54 | 0.470 | 11.91, 11.94, 11.83 |
| 64 / 16,384 chunk | 95.9 | 85.4 | 68.1 | 13.23 | 0.179 | 44.82, 44.36, 44.22 |

## Measurement and limits

- One GB10 on ARM64, driver `580.178.04`, SGLang source `871b8b40` with
  Torch `2.14.1+cu130`, FlashInfer `0.7.7`, Marlin FP4 and BF16 KV.
  The installed package reports `0.0.0.dev1+inkling2`. The pinned source
  and image ID in [RUN-0006](../../../../experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T02-45-05Z-admission64-sweep.md)
  identify the actual runtime. The language-only server used standard decoding,
  32,768 context, static fraction 0.55, 65,536 full and 52,428 sliding-window
  tokens. A full long context for every client would exceed the shared pools.
- The Python 3.12.12 loopback client kept up to C streams outstanding. Each
  replayed the exact 190-token prompt from [RUN-0005](../../../../experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T01-24-28Z-streaming-output-speed.md)
  with low reasoning, temperature zero and forced 128-token output via native
  `/generate`. The same token IDs keep length fixed. Unique salts prevented
  prefix reuse. Per-request counters and paired prompt and uncached histogram
  counts and sums verified it. Health checks and arithmetic smoke requests
  preceded timed traffic. Benchmark containers had no Docker health probe.
- Three exploratory trials at each point, each with `max(64, 3 × C)`
  measured requests, plus excluded warmup per level, following the
  [benchmark guide](../../../../BENCHMARKING.md). The main sweep order was
  8, 16, 32, 64, 4, 2, 1. Each new configuration repeated its own warmup.
  Three consecutive trials on a single host are a limited sample. The
  descriptive 95% intervals use Student's t with two degrees of freedom on
  the three trial throughput values. They do not quantify tail latency or minimum
  speed uncertainty. Warmup did not always stabilize temperature.
- Per-user speed is 127 token intervals divided by elapsed time between
  receipt of the first and last token. It excludes time to first token.
  We verified the client's minimum against raw event timestamps in each
  trial and took the lowest request over all three trials. More samples
  give more chances to see a slow request. These minima are observations,
  with no guaranteed floor. Latencies and mean decode pool measured requests.
- Total output counts all completed tokens divided by the client makespan
  including queueing and prefill, averaged over three trials. This explains
  why at C1 the aggregate can be lower than the slowest decode rate.
  Results cover a fixed short prompt and forced length. Arithmetic and stream
  integrity checks leave task quality, long-context behavior, bursty traffic
  and rare failures unqualified.

All **2,784 measured requests** succeeded in 30 trials, totaling 356,352
output tokens. No retractions, prompt reuse or active health probes were
observed during measurement. Arithmetic smoke checks succeeded on all three
configurations. Each benchmark container exited cleanly with no restart or OOM.
[RUN-0009](../../../../experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T04-22-24Z-pack-qualification.md)
verified the deployment defaults and confirmed shutdown of every instance.

[Pack and reproduction commands](../../../../../models/muse-glimmer-1.5-30b-nvfp4/README.md)
· [Journal](../../../../experiments/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/README.md)
· [Raw data and results.json on the Spark](/home/coral/inference-artifacts/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T02-44-55Z-concurrency)
