# 2026-11-22T17:46:04Z — DSpark versus native AIPerf comparison

Run ID: `RUN-0003`

- Status: resolved
- Phase: qualification / benchmark / analysis / shutdown complete
- Repo revision: `b41c654715a2e4391ea040a27c1bcd0edd07c9e9`, with uncommitted Inkling pack and benchmark changes
- Related turn: [Native baseline RUN-0002](2026-11-22T11-23-50Z-aiperf-baseline.md)
- Host: DGX Spark, GB10, aarch64, driver 580.178.04, 121.6875 GiB host RAM
- Model and bundled MTP revision: `thinkingmachines/Inkling-2-Mini@b85c3cfa615fc413cc9af3379f491b963f3b586a`
- Runtime: dedicated SGLang image digest `sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`; SGLang `0.0.0.dev1+g03fde9cc3.d20261120`, PyTorch 2.14.1+cu130, Python 3.12.16
- Artifacts: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T17-46-04Z-dspark-comparison/`

## Declared comparison

Enable the [official Spark DSpark recipe](https://docs.sglang.io/cookbook/autoregressive/ThinkingMachines/Inkling-2-Mini)
with eight draft tokens and all four recommended optimization switches:
`SGLANG_OPT_INKLING2_VERIFY_REL_BIAS_KERNEL`,
`SGLANG_OPT_DSV41_DSPARK_MID_FOLD`,
`SGLANG_OPT_DSV41_DSPARK_PREPARE_INPUTS_ONCE`, and
`SGLANG_OPT_DSV41_DSPARK_SKIP_PREFILLED_INPUTS`, each set to 1.
The bundled `mtp.safetensors` is 635,801,416 bytes. Pin the draft revision too.
Expose `ENABLE_DSPARK=1` as the recipe default and `0` for native decoding.

Compare with the completed RUN-0002 native baseline using AIPerf 0.12.0:
three trials of `max(64, 3*C) = 64` measured requests at concurrency 1, 2, and 4;
fixed 128 output tokens, synthetic 512-token prompt target, streaming, minimal
reasoning, temperature zero, and `ignore_eos=true`. Keep seeds `42+C` and verify
generated-input hashes against the baseline. Retain eight separate warmup-phase
requests per trial and the four-request export preflight with two warmup requests.
Three fixed trials are exploratory; no adaptive convergence claim.

Keep runtime/model revisions, FA4, TP1/EP1, BF16 activations, page 128, static
fraction 0.45, context 32768, max running requests four, decode graph four,
prefill graph four tokens, and chunked prefill 2048. Metrics/MFU counters enabled;
radix cache disabled. Require both total/uncached prompt histogram count deltas
to equal 72 per measured invocation and their token sums to match. Save resolved
server arguments, raw requests, server metrics, GPU telemetry, commands, sources,
input hashes, and independent shutdown evidence. Qualify all five live functional
tests before performance traffic.

Use RUN-0002's final thermal stationarity gate: trailing 60 seconds with at
least 55 seconds coverage, six equal time bins, temperature-mean range at most
2°C, absolute temperature slope at most 0.03°C/s, and power-mean CV at most 10%.
Start at 64 warmup requests per concurrency and permit at most three batches.
If a faster run provides less than 55 seconds coverage, double the next warmup
batch's request count; measured request counts remain unchanged. This coverage
extension is declared before DSpark traffic and would not change the native
baseline's actual batches, which all covered the window. Thresholds are
repository experiment choices, not NVIDIA recommendations.

Sample host `(MemTotal-MemAvailable)/MemTotal` every 0.5 seconds, stop at 75%,
and retain the user's strict below-80% limit. Compose caps cgroup memory at
80 GiB, allows no extra swap, and disables restart. The external controller
always stops/removes the service, including failures. NVML GPU memory is
unsupported on this GB10; report physical host RAM. Generic model FLOP/byte
estimators are incomplete for this architecture and speculative work; do not
claim hardware MFU or DRAM bandwidth from them.

## Commands and evidence

The preserved `controller.py` builds recipe image 0.2.0 and launches Compose
project `inkling-dspark-0e10` with `ENABLE_DSPARK=1`,
`INFERPACK_ENABLE_METRICS=1`, and `SGLANG_EXTRA_ARGS=--disable-radix-cache`.
It invokes `uv run --no-sync pytest -q` on the pack's opt-in live service tests,
then `uv run --no-sync python models/inkling-2-mini/sglang/targets/dgx-spark/benchmark-aiperf.py --artifacts <new-artifact-dir>/benchmark`.
The host controller is run with `uv run --no-project --python 3.12 python`.
The exact comparison plan is preserved before traffic in `comparison-plan.json`.

## Outcome

Recipe image `dgxspark/inkling-2-mini-sglang:0.2.0` built successfully
(`sha256:c231d1c667e8ff007c1f424ef4902c3b8e32ff5923d29fbc36c90ed9e8f14e0a`).
The shared validator and all five live tests passed (13.16 seconds). Resolved
server arguments confirmed DSPARK, eight draft tokens, pinned main/draft
revisions, all four optimization switches set to 1, three native loop passes,
and effective admission four requests. Existing launcher/container checks also
passed: 63 tests.

DSpark automatically reduced main-model token capacity from 949,248 to 643,712
at the same static fraction and resolved graph request sizes to `[1,2,3,4]`
versus native `[1,2,4]`. Both are far above this workload's token needs.
Engine-generated random seeds differ; client input seeds and hashes match and
sampling is greedy. These resolved differences are preserved explicitly as
part of the configuration comparison, rather than attributing everything to
one isolated kernel change.

The four-request/two-warmup export preflight passed. At c1 the first thermal
batch failed the stationarity gate (2.036°C range of temperature means,
0.03783°C/s slope); it remained excluded. The second passed with 0.107°C range,
0.00009°C/s slope, and 0.64% power-mean CV. C2 and c4 passed their first batches:
0.429/0.606°C mean ranges and 0.56%/0.59% power-mean CVs. All batches used 64
requests; the declared coverage extension was unnecessary. No engine, API,
measured-trial, or shutdown failure occurred.

All nine trials / 576 measured requests succeeded, with exactly 128 generated
tokens per request. Raw records independently confirmed HTTP 200, non-overlapping
warmup/profiling phases, and identical input hashes against each native trial.
Both histogram count deltas were 72 per trial, with matching total/uncached sums
and zero prompt reuse. Mean actual prompt lengths were 526.984–527 tokens.

| Client concurrency | Native tokens/s | DSpark tokens/s | DSpark sample SD | Change |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 36.640 | 33.816 | 0.045 | -7.71% |
| 2 | 57.369 | 51.373 | 0.014 | -10.45% |
| 4 | 86.451 | 77.290 | 0.799 | -10.60% |

DSpark decreased aggregate throughput at every tested concurrency. TTFT
improved at c2/c4 (435.36/589.28 ms versus 489.87/793.75 ms), while mean full
request latency increased at all levels. In-phase sampled acceptance gauges
averaged 2.096/2.122/2.169 accepted outputs per forward and 15.66%/16.04%/16.71%
draft acceptance. These are sampled periodic interval ratios, not a global
forward-weighted acceptance statistic. Installed source excludes the bonus slot
from the acceptance-rate denominator: seven draft proposals per configured
eight-token block.

Source inspection confirmed that generic decode FLOPs use generated/accepted
token counts and do not explicitly account for draft-head work or rejected
verification positions. Top-8 MoE multiplicity, routing, and loop gates are also
omitted. Counter-derived TFLOPS were retained as incomplete model-work estimates;
no hardware MFU or DRAM-bandwidth claim is made. NVML energy interval coverage
was at least 99.74% for DSpark. Unsupported GPU memory fields remain unavailable.

Across 5,779 host samples at 0.5-second intervals, peak physical RAM was
**62,040,743,936 bytes = 57.7799 GiB = 47.4822%**, at **17:51:11.939091Z**.
Maximum swap use was zero; neither the 75% safety stop nor 80% ceiling was reached.
Measurement completed at **18:34:12Z**. The controller removed its service with
shutdown exit 0 by **18:34:18Z**. Independent verification at **18:34:32Z** found
no running Docker containers, no GPU compute processes, and connection refused
on port 30000.

The [final comparison report](../../../../reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-dspark-comparison.md)
contains per-trial values, descriptive 95% intervals, latency, thermal windows,
acceptance and GPU/energy telemetry. `dspark-trials.json`, `dspark-summary.json`,
`comparison.json`, `matched-configuration.json`,
`resolved-configuration-differences.json`, `metric-accounting-review.json`, and
`final-verification.json` retain analysis and provenance at the artifact root.
Executed sources, all raw exports, commands and failed warmup windows are kept.
The earlier native journals and artifacts remain unchanged.

## Lesson

A bundled draft and a working official recipe do not guarantee higher throughput
for a particular workload. Compare the same inputs, cache state and request
budget, retain latency tradeoffs and trial variation, and inspect speculative
metric definitions before interpreting acceptance or estimated efficiency.
Warmup must establish stationarity before measured traffic.

## Next step

None for the requested comparison. DSpark remains the requested recipe default;
`ENABLE_DSPARK=0` selects the higher-throughput native configuration for this
synthetic short-text workload. Other prompt distributions and output lengths
were not measured.
