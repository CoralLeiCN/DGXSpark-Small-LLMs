# 2026-11-22T11:23:50Z — AIPerf uncached concurrency baseline

Run ID: `RUN-0002`

- Status: resolved
- Phase: benchmark / analysis / shutdown complete
- Related turns: [Functional qualification](2026-11-22T01-21-33Z-initial-sglang-qualification.md)
- Repo revision: `b41c654715a2e4391ea040a27c1bcd0edd07c9e9`, with the uncommitted Inkling pack and benchmark runner
- Host/GPU: DGX Spark, aarch64, NVIDIA GB10, driver 580.178.04, 121.6875 GiB physical host RAM
- Image: `lmsysorg/sglang:inkling-2-mini@sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`
- Engine/runtime: SGLang `0.0.0.dev1+g03fde9cc3.d20261120`, Python 3.12.16, PyTorch 2.14.1+cu130, Transformers 5.19.0, FlashInfer 0.7.4, container CUDA 13.0.3
- Model: `thinkingmachines/Inkling-2-Mini`, revision `b85c3cfa615fc413cc9af3379f491b963f3b586a`, mixed NVFP4/MXFP8
- Client: AIPerf 0.12.0 in an isolated uv-managed Python 3.12.12 environment on the same host
- Artifacts: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline/`

Final report: [AIPerf uncached concurrency baseline](../../../../reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-aiperf-baseline.md).

## Round 1: initial declared protocol (preliminary)

This is an exploratory performance baseline under [BENCHMARKING.md](../../../../BENCHMARKING.md),
not a comparison between engines or speculative-decoding configurations.

- Client concurrency: 1, 2, 4; server admission: four requests.
- Three measured trials per concurrency, with `max(64, 3*C) = 64` requests in each
  trial: 576 measured requests total. Fixed trial count; no adaptive convergence claim.
- Four-request telemetry/export preflight; eight separate warmup requests before
  each concurrency's trials. Preflight/warmup are excluded from measured results.
- Synthetic target: 512 input tokens, fixed 128 generated tokens, streaming,
  temperature zero, `ignore_eos=true`, native minimal reasoning effort. Actual
  server token counts, including chat-template overhead, are retained.
- Measured seed: `42 + concurrency`, reused for all three trials at that
  concurrency. Warmup seed: `1042 + concurrency`. Input hashes are checked.
- Radix caching is explicitly disabled for this uncached baseline. Verify zero
  cached prompt tokens from total/uncached prompt histogram deltas, with both
  count deltas matching the actual completed request count.
- Relative to RUN-0001, metrics and MFU counters are enabled and radix caching is
  disabled. All other serving bounds remain unchanged: static fraction 0.45,
  context 32K, four concurrent requests, native three loop passes, no DSpark.
- Preserve raw AIPerf requests/responses, aggregates, per-request records, generated
  inputs, server metrics and GPU telemetry. Check exports in the small preflight
  before the measured sweep. Record missing telemetry as unavailable.
- Report trial variability and descriptive 95% Student-t intervals across three
  trial means; avoid strong tail-latency or rare-failure conclusions.
- Host RAM watchdog samples every 0.5 seconds and stops this experiment's
  container at 75%, below the user's 80% limit. Compose retains its 80 GiB cgroup
  cap, no additional swap allowance, and no automatic restart. Controller always
  removes its service after completion or failure.

## Warmup diagnosis and separately declared round 2

Round 1's first measured c1 trial warmed from 52°C to 73°C. Its eight-request
warmup did not establish a thermal plateau. Two c1 trials completed successfully
and remain in the parent `benchmark/` directory as preliminary evidence. The
third invocation was intentionally interrupted at 11:37:56Z; its execution
artifact records `error: signal 2` and child exit 143. The controller recorded
the nonzero client exit and successfully removed the service at 11:38:02Z.
Round 1 is not used for the final controlled-warmup baseline.

Before new measured traffic, round 2 is declared separately under `round-2/`:

- Keep the same workload, concurrency levels, three trials, 64 measured requests,
  seeds, cache policy, model/runtime, graph settings, and RAM/shutdown limits.
- At each concurrency, run thermal warmup in batches of 64 requests, up to three
  batches. Accept a trailing 60-second telemetry window with at least 55 seconds
  of coverage only if temperature range is at most 3°C, absolute temperature
  slope is at most 0.03°C/s, and power coefficient of variation is at most 15%.
  These thresholds are declared repository experiment choices, not NVIDIA rules.
  Stop as inconclusive if the plateau cannot be established within three batches.
- Add eight AIPerf warmup-phase requests inside each measured invocation to
  bridge client startup/cooldown. They are excluded from all profiling metrics,
  per-request timing windows, GPU/energy/FLOP analysis, and the 64 measured count.
- The metrics-before/after counter check covers all 72 completed requests in
  each invocation; both histogram counts must equal 72 and their token sums
  must be equal. Zero nonnegative cached tokens over the whole invocation also
  establishes zero reuse within the measured phase.
- Validate the changed phase/export behavior first with four profiling requests
  and two internal warmup requests. Keep all requests and phase metadata.
- Retain both protocols and all preliminary/cancelled artifacts; do not overwrite
  round 1 or merge its results into the new three-trial averages.

## Round 2 outcome and separately declared continuation

Round 2 passed the revised phase/counter preflight (four profiling plus two
warmup requests). C1 passed its raw-range gate on the second 64-request warmup
batch: 67–70°C, slope 0.0090°C/s, power CV 5.51%. All three c1 trials then
completed successfully, with identical generated-input hashes and zero cache
reuse. Their mean throughput was 36.64025 tokens/s. These completed results are
retained; they do not need to be rerun because later warmup validation failed.

At c2 the three warmup batches had instantaneous ranges of 5, 6, and 5°C, but
temperature slopes of 0.00064, 0.01120, and 0.00276°C/s, and power CVs below 10%.
The runner correctly stopped at its declared limit before measured c2 traffic,
reporting `Thermal stabilization failed after three batches at concurrency 2`.
The controller removed its service. Detailed telemetry review showed that six
roughly ten-second temperature means spanned only 0.34°C and 0.79°C in the first
two c2 windows. Instantaneous thermal variation is a poor stationarity criterion
for this batched workload. `round-2/thermal-window-review.json` retains this
diagnosis, without rewriting the original gate results.

Before further measured traffic, a continuation is declared under `round-3/`:

- Run only the still-unmeasured concurrency levels 2 and 4. Retain round 2's
  three completed c1 trials. All model/runtime, workload, seeds, request counts,
  cache checks, internal warmup phases, and sampling/trial rules remain the same.
- Keep 64-request thermal warmup batches and a maximum of three batches. Keep
  the trailing 60-second window, minimum 55-second coverage, and absolute
  temperature slope limit 0.03°C/s.
- Replace the instantaneous-amplitude gate with a stationarity check of mean
  temperature and power: partition the window into six equal time bins, require
  the range of temperature means to be at most 2°C, and the CV of power means to
  be at most 10%. Retain instantaneous temperature range and power CV as
  diagnostics. Cyclic workload amplitude is not evidence of a rising mean.
  These are experiment choices, not universal NVIDIA limits. This final
  definition was set at the controller's pre-client barrier, before any
  continuation benchmark traffic; the pretraffic review/declaration artifacts
  retain that timing.
- Round 2's last c1 warmup also satisfies the continuation's criteria: its six
  bin means span 0.43°C and its original instantaneous bound was stricter.
  Retain explicit source-round provenance for each final result.
- The repository runner now automates the same raw/phase/GPU export inspection
  performed manually before round 2. This helper was verified against the saved
  real preflight exports; measurement logic and workloads are unchanged. The
  exact runner source used for each round remains archived in that round.

## Commands and artifacts

The artifact directory's `controller.py` starts the existing Compose pack with
`INFERPACK_ENABLE_METRICS=1` and `SGLANG_EXTRA_ARGS=--disable-radix-cache`, waits
for readiness, validates inference, runs the target-local `benchmark-aiperf.py`,
and captures logs/state before calling Compose down. The Compose project is
`inkling-aiperf-0e10`.

Recorded continuation commands (choose fresh artifact/OUT paths before replay):

```bash
inkling_artifacts=/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline
uv run --no-project --python 3.12 python "${inkling_artifacts}/round-3/controller.py"
# That controller invokes:
uv run --no-sync python \
  models/inkling-2-mini/sglang/targets/dgx-spark/benchmark-aiperf.py \
  --artifacts "${inkling_artifacts}/round-3/benchmark" --concurrency 2 4
```

Exact per-phase AIPerf commands, seeds, workload, UTC boundaries, exit state,
and exports are saved under `benchmark/`, `round-2/benchmark/`, and
`round-3/benchmark/`. Each round's declared protocol was saved in its
`benchmark/protocol.json` before timed traffic. The explicit pre-client barrier
and `round-3/final-protocol-declaration.json` preserve the continuation's final
stationarity definition before its preflight began. The exact source for every
executed round is archived separately; no earlier round was overwritten.

## Observation and verification

The final grid combines round 2's three completed c1 trials with round 3's three
c2 and three c4 trials. All 576 measured requests succeeded; each invocation had
eight separate warmup requests and 64 profiling requests. Independent raw-record
checks confirm no overlap between warmup completion and profiling start, HTTP
200 for every measured request, fixed 128 generated tokens, and no cancellations.
Input hashes matched across the three trials at each concurrency. Both server
histogram count deltas were 72 per invocation, with equal total/uncached token
sums and zero cached prompt tokens. The actual mean prompt length was
526.98–527.00 tokens, including template overhead.

| Concurrency | Trials / measured requests | Source | Mean output tokens/s | Mean TTFT, ms | Mean request latency, s |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 3 / 192 | round-2 | 36.640 | 290.07 | 3.4912 |
| 2 | 3 / 192 | round-3 | 57.369 | 489.87 | 4.4605 |
| 4 | 3 / 192 | round-3 | 86.451 | 793.75 | 5.9189 |

The final thermal gates passed for c1 (revalidated), c2, and c4. Their six-bin
temperature mean ranges were 0.43, 1.50, and 0.75°C; power-bin mean CVs were
0.16%, 1.05%, and 2.52%. The final report retains sample standard deviations,
descriptive 95% t intervals, per-trial values, GPU utilization/power/temperature,
and NVML energy. All warmup and diagnostic rounds remain excluded from final
performance averages.

Source inspection established an estimator limitation: SGLang counts 48 looped
layer visits but uses a generic dense-MLP formula without top-8 expert
multiplicity, routing, or loop gates. Counter-derived TFLOPS were retained as
incomplete model-work estimates, not hardware TFLOPS or MFU. Byte estimates use
BF16 dtype sizes rather than packed NVFP4/MXFP8 traffic and do not establish
DRAM bandwidth. AIPerf's NVML energy counter unit was verified as MJ, converted
from the NVML mJ counter with factor `1e-9`. In-phase counter differences were
converted to joules; their retained time coverage exceeded 99.68% in every trial.
Unsupported GB10 GPU memory fields are recorded as unavailable, not zero.

Across 8,126 samples in 0.5-second monitor segments, peak host RAM was
**67,684,392,960 bytes = 63.0360 GiB = 51.8015%** at
**12:28:15.531813Z**. Maximum observed swap use was zero. Neither the 75% safety
stop nor the user's 80% ceiling was reached.

Final measurement completed at **12:35:20Z**. The final controller returned
shutdown exit 0 and removed its container/network by **12:35:24Z**. Independent
host verification at **12:36:06Z** found no running Docker containers, no GPU
compute processes, and connection refused on port 30000. Earlier diagnostic
controllers also removed their services successfully.

`baseline-trials.json`, `baseline-summary.json`, `final-verification.json`, and
`source-manifest.json` at the artifact root preserve merged result provenance,
statistics, cleanup/RAM evidence, and source hashes. Per-round raw records,
metrics, inputs, commands, protocols, exceptions and exit states remain in
their original directories. `estimator-review.json`, `estimator-source/`,
`round-2/thermal-window-review.json`, and
`c1-stationarity-revalidation.json` preserve the diagnostic evidence.
The prior functional journal remains unchanged.

## Lesson

Use warmup telemetry to check stationarity; instantaneous amplitude can reflect
cyclic batched work even when the mean has settled. Declare a revised protocol
before new measured traffic and retain rejected/preliminary rounds. Completed
trials can be reused with explicit provenance and revalidation of workload,
cache conditions, and warmup acceptance. Inspect model-work estimators before
using their FLOP or byte counters for architecture-specific efficiency claims.

## Next step

None for this uncached text baseline. Full-context, vision/tool performance,
larger admission, and DSpark comparisons were outside this experiment.
