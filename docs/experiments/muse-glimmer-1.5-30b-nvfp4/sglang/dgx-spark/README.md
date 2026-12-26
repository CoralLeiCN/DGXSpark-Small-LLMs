# Muse Glimmer 1.5 30B NVFP4 · SGLang · DGX Spark

This journal follows the [experiment guide](../../../README.md). The first
deployment uses the [upstream SGLang cookbook](https://docs.sglang.io/cookbook/autoregressive/Meta/MuseGlimmer1.5).

Runs recorded: 5

Next run ID: `RUN-0006`

| Run ID | Time (UTC) | Status | Outcome |
| --- | --- | --- | --- |
| `RUN-0001` | 2026-12-24T15:22:06Z | open | [Cold downloads delayed SGLang startup](2026-12-24T15-22-06Z-cold-downloads-pending.md) |
| `RUN-0002` | 2026-12-25T23:21:09Z | open | [Cold download recovery after the supervisor timed out](2026-12-25T23-21-09Z-recover-downloads-after-timeout.md) |
| `RUN-0003` | 2026-12-25T23:49:03Z | workaround | [Pinned source resolves Muse flags on a cached ARM64 runtime](2026-12-25T23-49-03Z-cached-runtime-preflight.md) |
| `RUN-0004` | 2026-12-26T00:50:05Z | resolved | [Updated kernel dependencies qualify chat and tool calls](2026-12-26T00-50-05Z-chat-and-tool-calls-qualified.md) |
| `RUN-0005` | 2026-12-26T01:24:28Z | resolved | [Measured 15.30 tok/s for one stream and 106.15 total tok/s at concurrency eight](2026-12-26T01-24-28Z-streaming-output-speed.md) |
