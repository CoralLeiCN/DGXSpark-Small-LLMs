# Inkling 2 Mini — SGLang — DGX Spark Experiment Journal

Deployment recipe: [`models/inkling-2-mini/sglang/targets/dgx-spark/`](../../../../../models/inkling-2-mini/sglang/targets/dgx-spark/)

Runs recorded: 4

Next run ID: `RUN-0005`

| Run ID | Time (UTC) | Status | Outcome |
| --- | --- | --- | --- |
| `RUN-0001` | 2026-11-22T01:21:33Z | resolved | [Chat, streaming, image, and tool round trip qualified; stopped; 50.85% peak host RAM](2026-11-22T01-21-33Z-initial-sglang-qualification.md) |
| `RUN-0002` | 2026-11-22T11:23:50Z | resolved | [AIPerf c1/c2/c4: 576 measured requests; 51.80% peak host RAM; stopped](2026-11-22T11-23-50Z-aiperf-baseline.md) |
| `RUN-0003` | 2026-11-22T17:46:04Z | resolved | [DSpark 7.7–10.6% lower throughput; 576 measured requests; 47.48% peak RAM; stopped](2026-11-22T17-46-04Z-dspark-comparison.md) |
| `RUN-0004` | 2026-11-22T19:47:07Z | workaround | [Optimized DSpark: 22.1–47.8% above native; 54.16% peak RAM; stopped; cold-shape warmup required](2026-11-22T19-47-07Z-optimized-dspark.md) |

Final report: [AIPerf uncached concurrency baseline](../../../../reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-aiperf-baseline.md).

Comparison: [DSpark versus native decoding](../../../../reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-dspark-comparison.md).

Optimized comparison: [Matched AIPerf results](../../../../reports/inkling-2-mini/sglang/dgx-spark/2026-11-22-optimized-dspark.md).
