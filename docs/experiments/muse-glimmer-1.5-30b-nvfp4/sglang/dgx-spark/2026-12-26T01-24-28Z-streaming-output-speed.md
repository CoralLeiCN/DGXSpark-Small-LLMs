# 2026-12-26T01:24:28Z · Streaming output speed at one and eight active requests

Run ID: `RUN-0005`

- Status: resolved
- Phase: exploratory inference benchmark
- Related turn: [Live SGLang qualification](2026-12-26T00-50-05Z-chat-and-tool-calls-qualified.md)
- Repo revision: `aa69307a82b330434e061af49dc455a15305f639`
- Host: DGX Spark, Linux ARM64, NVIDIA GB10, driver `580.178.04`
- Container: `dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached-kernels`, image ID `sha256:3873f0dab9500254525f45c7f22d60599a927d73a4e44b826ddb0d73a19d22fa`
- Engine: SGLang source `871b8b40bbc70334b8384e1d7f8f60dcc05a7b00`, Torch `2.14.1+cu130`, FlashInfer `0.7.7`, standard decoding, BF16 KV cache, 32,768-token context, server admission limit 8
- Model: `meta-models/Muse-Glimmer-1.5-30B-NVFP4`, revision `10be8b0abc62ea899ac715f7d9ad29517b203604`, ModelOpt mixed precision
- Artifacts: [Raw benchmark directory](/home/coral/inference-artifacts/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26T01-24-04Z-decode-PG6GTQ)

## Workload and protocol

A Python 3.12.12 loopback client streamed the native SGLang `/generate`
endpoint. It replayed a fixed Muse chat prompt rendered with low reasoning
effort and tokenized by the serving tokenizer. Every request used 190 prompt
tokens and generated 128 tokens with greedy sampling and `ignore_eos=true`.
The exact token IDs and client source are retained with the artifacts. Each
request had a unique `cache_salt`. All 384 measured requests reported zero
cached prompt tokens.

Both concurrency settings used three exploratory trials of
`max(64, 3 * concurrency)` or 64 measured requests each. The preflight and
warmup traffic were excluded. Warmup was 12 requests at concurrency 1 and
24 requests at concurrency 8. The declared temperature rule triggered one
additional 24-request warmup at concurrency 8. The final 15-second
temperature range was 1 °C at concurrency 1 and 3 °C after each warmup
at concurrency 8. The warmed service ran the trials consecutively.

```bash
uv run --no-project --python 3.12 python -u "$artifact_dir/benchmark.py" run "$artifact_dir"
```

`benchmark-command.txt` records the exact invocation, including the uv
cache path. `plan.json`, `workload.json`, phase summaries, per-request
stream timestamps, and `exit-state.json` capture the settings and outcomes.

## Results

| Active requests | Successful trials | Requests passed | Mean decode tok/s per stream | Per-trial decode range | Mean total output tok/s | P50 first token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 192 | 15.30 | 15.21–15.40 | 15.11 | 170 ms |
| 8 | 3 | 192 | 14.98 | 14.96–15.00 | 106.15 | 1,251 ms |

Per-stream decode uses the increase in server-reported token count between
the first and last token-bearing stream events, divided by their elapsed
time. Total throughput divides all 8,192 output tokens in a trial by the
client makespan, which includes prefill and queuing. The mean total
throughputs across the three consecutive trials had descriptive 95%
Student-t intervals of 14.82–15.40 tok/s at concurrency 1 and
105.80–106.51 tok/s at concurrency 8. Across the six trials the client
received 49,152 measured output tokens.

| Active requests | Trial means, decode tok/s per stream | Trial total output tok/s | Mean GPU util. | Mean board power | Mean GPU temperature | Board energy over measured trials |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 1 | 15.40, 15.28, 15.21 | 15.24, 15.08, 15.01 | 95.9% | 45.4 W | 82.3 °C | 73.27 kJ |
| 8 | 14.96, 14.97, 15.00 | 106.01, 106.15, 106.30 | 95.8% | 48.0 W | 79.4 °C | 11.03 kJ |

The live service returned HTTP 404 at `/metrics`. The run retained available
`/server_info` fields, request queue and cache counters, and engine logs
instead of restarting the service. Prometheus counters and estimated FLOPs
were unavailable. NVML recorded GPU utilization, temperature, board power,
and cumulative hardware energy. The normal Docker health checks continued
during the run. The engine access log contains 444 successful benchmark
generation requests, including 60 warmups.

All six measured trials finished at 2026-12-26T01:58:05Z with exit code 0.
The container remained healthy with zero restarts and no OOM event.
