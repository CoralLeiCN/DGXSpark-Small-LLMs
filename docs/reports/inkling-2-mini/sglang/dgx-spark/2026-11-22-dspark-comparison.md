# Inkling 2 Mini: DSpark versus native decoding on DGX Spark

The official eight-token DSpark configuration was compared with the
[native baseline](2026-11-22-aiperf-baseline.md) using AIPerf 0.12.0.
The table reports aggregate output-token throughput, averaged over three trials
of 64 measured requests per concurrency. This is an exploratory, sequential
configuration comparison on one GB10, not a randomized crossover experiment.

| Client concurrency | Native tokens/s | DSpark tokens/s | DSpark/native | Change |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 36.640 | 33.816 | 0.923× | -7.71% |
| 2 | 57.369 | 51.373 | 0.895× | -10.45% |
| 4 | 86.451 | 77.290 | 0.894× | -10.60% |

DSpark reduced aggregate throughput at every tested concurrency. DSpark remains
enabled in the recipe as requested; `ENABLE_DSPARK=0` selects native decoding.

TTFT improved at concurrency 2 and 4, while mean full request latency increased
at all three levels. The latency and acceptance tables below retain that tradeoff.

The findings apply to these synthetic short-text prompts and output limits.
Draft acceptance and the performance tradeoff can change with natural text,
reasoning effort, sequence lengths, and concurrency.

## Configuration and matched workload

- Hardware: one NVIDIA GB10, DGX Spark aarch64, driver 580.178.04,
  121.6875 GiB physical shared host RAM.
- Model/tokenizer and bundled MTP revision:
  `thinkingmachines/Inkling-2-Mini@b85c3cfa615fc413cc9af3379f491b963f3b586a`.
  Mixed NVFP4/MXFP8 checkpoint, BF16 activations. The bundled `mtp.safetensors`
  is 635,801,416 bytes; no separate draft repository was used.
- Both configurations use image digest
  `sha256:efac853b46811ccb760545b7b29e7119bdf907537ccf6e863fac3011fe8b98de`,
  SGLang `0.0.0.dev1+g03fde9cc3.d20261120`, Python 3.12.16,
  PyTorch 2.14.1+cu130, Transformers 5.19.0, FlashInfer 0.7.4, CUDA 13.0.3.
- Same FA4, TP1/EP1, page size 128, static memory fraction 0.45,
  32,768-token context, effective admission four requests, decode graph four
  requests, prefill graph four tokens, and chunked prefill 2,048 tokens.
  Both retain the native three loop passes with loop-cache sharing disabled.
- Native has speculative decoding disabled. DSpark sets `--speculative-algorithm
  DSPARK --speculative-num-draft-tokens 8`, pins the draft revision, and enables
  `SGLANG_OPT_INKLING2_VERIFY_REL_BIAS_KERNEL`,
  `SGLANG_OPT_DSV41_DSPARK_MID_FOLD`,
  `SGLANG_OPT_DSV41_DSPARK_PREPARE_INPUTS_ONCE`, and
  `SGLANG_OPT_DSV41_DSPARK_SKIP_PREFILLED_INPUTS`, each set to 1. These come from
  the [official Spark recipe](https://docs.sglang.io/cookbook/autoregressive/ThinkingMachines/Inkling-2-Mini).
  This measures that complete configuration, including its optimizations.
- Client: AIPerf 0.12.0 in isolated uv-managed Python 3.12.12 on the same host.
  Streaming chat, synthetic 512-token prompt target (approximately 527 actual
  server tokens including template overhead), exactly 128 generated tokens,
  temperature zero, minimal reasoning, `ignore_eos=true`.
- At each concurrency 1/2/4: three fixed trials, each with
  `max(64,3*C)=64` measured requests and eight excluded internal warmup requests.
  Each configuration contributes 576 measured requests. Measured seed `42+C`;
  every DSpark trial's generated-input hash matches its native counterpart.
- Metrics/MFU counters enabled; radix cache explicitly disabled. Every trial's
  total and uncached prompt histogram counts increased by 72, with equal token
  sums: zero prompt-cache reuse. Warmup/profiling phase separation and all raw
  measured HTTP 200 responses were independently verified.
- Both use the baseline's final thermal stationarity rule: trailing 60 seconds,
  at least 55 seconds coverage, six equal time bins, temperature-mean range at
  most 2°C, absolute slope at most 0.03°C/s, power-mean CV at most 10%.
  Start with 64 warmup requests; maximum three batches per concurrency. DSpark's
  declared extension doubles the next batch only if coverage is too short.
  These thresholds and the 64-request floor are repository choices; see
  [benchmarking rules](../../../../BENCHMARKING.md).

DSpark's automatic allocation reduces main-model token capacity from 949,248
to 643,712 at the same static fraction because draft state also needs memory.
Both are far above this short-prompt workload. The runtime resolves native
decode graph sizes to `[1,2,4]` and DSpark verify/decode sizes to `[1,2,3,4]`;
both retain maximum batch four. Engine-generated random seeds differ between
launches; client dataset seeds match exactly and sampling is greedy at
temperature zero. Resolved differences are retained explicitly. These runtime
effects are part of the DSpark configuration comparison.

The native trials were collected earlier that day (c1 from baseline round 2,
c2/c4 from round 3), and retain their original provenance and diagnostics.
DSpark passed the shared validator and all five live checks: identity/readiness,
exact chat, streaming, image, and tool round trip. This is functional smoke
coverage, not a quality-equivalence evaluation.

## Trial variability and latency

The intervals below are descriptive 95% Student-t intervals across three trial
means (df=2). No adaptive convergence claim, strong tail-latency claim, or
rare-failure guarantee is made from this sample budget.

| Concurrency | Mode | Mean tokens/s | Sample SD | 95% interval | Mean TTFT, ms | Mean request latency, s | Mean ITL, ms |
| ---: | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 1 | Native | 36.640 | 0.004 | 36.631–36.650 | 290.07 | 3.4912 | 25.206 |
| 1 | DSpark | 33.816 | 0.045 | 33.705–33.927 | 322.20 | 3.7827 | 27.248 |
| 2 | Native | 57.369 | 0.161 | 56.969–57.770 | 489.87 | 4.4605 | 31.265 |
| 2 | DSpark | 51.373 | 0.014 | 51.338–51.409 | 435.36 | 4.9523 | 35.566 |
| 4 | Native | 86.451 | 0.286 | 85.740–87.162 | 793.75 | 5.9189 | 40.355 |
| 4 | DSpark | 77.290 | 0.799 | 75.306–79.275 | 589.28 | 6.4999 | 46.540 |

| Concurrency | DSpark trial | Tokens/s | TTFT, ms | Request latency, s |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 33.845 | 322.33 | 3.7795 |
| 1 | 2 | 33.765 | 321.34 | 3.7883 |
| 1 | 3 | 33.838 | 322.95 | 3.7802 |
| 2 | 1 | 51.372 | 435.15 | 4.9526 |
| 2 | 2 | 51.360 | 435.14 | 4.9533 |
| 2 | 3 | 51.388 | 435.79 | 4.9509 |
| 4 | 1 | 76.575 | 609.87 | 6.5585 |
| 4 | 2 | 78.152 | 573.23 | 6.4306 |
| 4 | 3 | 77.144 | 584.75 | 6.5105 |

## Thermal warmup and speculative acceptance

The following table retains every DSpark warmup batch, including any rejected
window. All warmup requests are excluded from headline measurements.

| Batch | Requests | Window, s | Temperature-mean range, °C | Temperature slope, °C/s | Power-mean CV | Passed |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| c1-thermal-warmup-1 | 64 | 59.51 | 2.036 | 0.03783 | 0.78% | False |
| c1-thermal-warmup-2 | 64 | 59.54 | 0.107 | 0.00009 | 0.64% | True |
| c2-thermal-warmup-1 | 64 | 59.68 | 0.429 | 0.00227 | 0.56% | True |
| c4-thermal-warmup-1 | 64 | 59.65 | 0.606 | 0.00875 | 0.59% | True |

| Concurrency | Sampled accept length | Sampled draft acceptance | Configured draft tokens |
| ---: | ---: | ---: | ---: |
| 1 | 2.096 | 15.66% | 8 |
| 2 | 2.122 | 16.04% | 8 |
| 4 | 2.169 | 16.71% | 8 |

These are means of in-phase samples of SGLang's periodic gauges, averaged across
trials. They are descriptive and may retain a preceding reporting interval at
phase boundaries; they are not a global forward-weighted acceptance rate.
Installed source defines accept length as accepted drafts plus bonus/non-draft
outputs per forward request-count. Draft acceptance uses correct draft proposals
divided by forward request-count times `(8-1)`, excluding the bonus slot.
Raw gauge samples and the verification-call counter remain in server exports.

## GPU telemetry and estimate limitations

| Concurrency | Mode | Mean GPU utilization | Mean NVML power, W | Temperature, °C | Mean NVML energy/trial, J | Minimum energy coverage | Generic estimated TFLOPS/GPU |
| ---: | --- | ---: | ---: | --- | ---: | ---: | ---: |
| 1 | Native | 95.88% | 35.39 | 66–72 | 7710.4 | 99.91% | 0.519 |
| 1 | DSpark | 95.73% | 38.96 | 71–78 | 9214.3 | 99.88% | 0.474 |
| 2 | Native | 95.75% | 37.31 | 69–80 | 5219.4 | 99.77% | 0.813 |
| 2 | DSpark | 95.99% | 41.97 | 73–79 | 6533.7 | 99.80% | 0.721 |
| 4 | Native | 95.60% | 38.54 | 67–75 | 3567.1 | 99.69% | 1.225 |
| 4 | DSpark | 96.00% | 46.13 | 74–81 | 4777.8 | 99.74% | 1.085 |

GPU metrics are sampled inside each profiling interval. Energy is the monotonic
NVML counter delta over the retained interval (AIPerf unit MJ, multiplied by
1e6 for J), not whole-system wall energy. GPU memory fields are unsupported on
this GB10; host physical memory is measured separately.

Generic estimated TFLOPS is `delta(estimated_flops_per_gpu)/seconds/1e12`.
The estimator counts 48 looped layer visits but omits top-8 expert multiplicity,
routing and loop gates. Its decode input is generated/accepted token count;
draft-head work and rejected verification positions are not explicitly modeled.
It cannot establish DSpark hardware efficiency or MFU. Estimated bytes use BF16
dtype sizes rather than packed NVFP4/MXFP8 storage and do not model batch weight
reuse. Neither those counters nor NVML memory activity establish DRAM bandwidth.
The source and accounting review are preserved with the artifacts.

## Online follow-up: other DGX Spark results

Research checked 2026-11-22; these are external reports, not additional local
experiments. The [knapcio SGLang + DSpark recipe, v2.4](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/blob/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559/README.md)
reports 40.6 → 64.1 decode tokens/s on 73 Speedbench prompts, and 33.2 → 52.9
for single-stream prose. Its optimized c4 prose aggregate is 107.3 tokens/s.
Both arms use DSpark: this isolates its overlay stack, not DSpark on versus off.
It uses our same SGLang base-image digest, but model revision `ed40e7da`,
different context/memory settings, prompts, reasoning effort, and metric
aggregation. Its decode-only geometric mean cannot be treated as a matched
speedup against our AIPerf end-to-end aggregate throughput.

Published [raw host-05](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/blob/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559/results/V24-s05/V24F-s05-speedbench.json)
and [host-06](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/blob/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559/results/V24-s06/V24F-s06-speedbench.json)
JSON exports each contain 73 successful requests, with decode geometric means
63.88/64.28 tokens/s (aggregate decode 61.30/61.66). These are two standalone
hosts, not a two-GPU serving setup. Their reported verification length falls
slightly, 2.45 → 2.38 outputs/step, while step time falls 60.9 → 37.4 ms.
This suggests runtime improvements can matter even without higher acceptance.

Their [live-engine profile](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/blob/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559/docs/profile/PROFILE.md)
measures stock c1 at 60.39 ms/step: draft 9.72 ms, target verify 50.52 ms,
including 30.19 ms of MoE grouped GEMMs, with only 0.39 ms GPU idle time.
The [overlay implementation guide](https://github.com/knapcio/Inkling-2-Mini-1x-DGX-Spark/blob/5b42d3f52d9a0f4fbcb24f09e56c3268e17eb559/overlay/README.md)
describes confidence-based verification caps, cheaper draft proposals, packed
projections, and tuned MoE/attention kernels. These are custom patches whose
correctness and benefit still need local qualification.

The released v2.4 defaults leave only 15.7–16.4 GiB MemAvailable, falling to
14.8–15.6 GiB in its worst-case check: approximately 87–88% host RAM used.
This exceeds our 80% ceiling. Any local trial must retain our 75% watchdog and
reduce memory reservations; no published speed is established under our limit.

The [official vLLM benchmarking guidance](https://recipes.vllm.ai/thinkingmachines/Inkling-2-Mini#benchmarking)
explicitly warns that random-token prompts can suppress DSpark acceptance and
recommends realistic SPEED-Bench text. Inspection of our retained `inputs.json`
shows Shakespeare excerpts, not random-token noise; the warning alone does not
establish why our acceptance was low. Our matched synthetic test remains valid
for its workload, but does not establish general DSpark performance. A comparison
using purposeful chat/code instructions should precede attributing the slowdown
to hardware limits.

Another [firsthand vLLM + DSpark recipe](https://github.com/tonyd2wild/Inkling-2-Mini-NVFP4-DGX-Spark)
reports 47.7 decode tokens/s over 69 sequential tool-evaluation scenarios and
40–45 on short chats. Its standard tier leaves 20.2 GiB MemAvailable, also
exceeding our allowed RAM use. No external recipe was executed during this
research; local services remain stopped.

## RAM limit, shutdown, and artifacts

Peak DSpark host RAM was **47.48% (57.78 GiB)** at `2026-11-22T17:51:11.939091+00:00`, across 5,779 samples at 0.5-second intervals. Maximum observed swap use was zero. The watchdog's 75% stop threshold and the user's 80% ceiling were never reached. Compose also retained its 80 GiB cgroup cap, no extra swap allowance, and no automatic restart.

The controller completed shutdown with exit 0 at `2026-11-22T18:34:18.325324+00:00`. Independent verification at `2026-11-22T18:34:32.448763+00:00` found no running Docker containers, no GPU compute processes, and connection refused on port 30000. The native baseline's peak was 51.80%, with its services also stopped.

Raw DSpark artifacts: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T17-46-04Z-dspark-comparison/`. Native artifacts: `/home/coral/inference-artifacts/inkling-2-mini/sglang/dgx-spark/2026-11-22T11-23-50Z-aiperf-baseline/`.

Retained evidence includes the pretraffic comparison plan and source hashes,
resolved arguments and optimization environment, qualification outputs, exact
commands, phase timestamps, all raw inputs/responses, GPU/server exports,
per-trial cache checks, thermal gates, telemetry/accounting analyses,
`dspark-trials.json`, `dspark-summary.json`, `comparison.json`,
`matched-configuration.json`, and `final-verification.json`.

The [RUN-0003 journal](../../../../experiments/inkling-2-mini/sglang/dgx-spark/2026-11-22T17-46-04Z-dspark-comparison.md)
records the bounded experiment. The recipe's `ENABLE_DSPARK=1` default enables
the requested configuration; set it to `0` for the measured native baseline.
The benchmark client expects a ready server and does not own service lifetime;
the preserved external controller owns the RAM watchdog and cleanup.
