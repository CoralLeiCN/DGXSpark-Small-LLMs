# 2026-12-25T23:21:09Z · Recover cold downloads after supervisor timeout

Run ID: `RUN-0002`

- Status: open
- Phase: image pull and checkpoint download
- Related turn: [RUN-0001](2026-12-24T15-22-06Z-cold-downloads-pending.md)
- Repo revision: `aa69307a82b330434e061af49dc455a15305f639`
- Host: DGX Spark, Linux ARM64, NVIDIA GB10, driver `580.178.04`, Docker `29.6.2`
- Container: `lmsysorg/sglang:dev-muse-glimmer-15`, ARM64 manifest `sha256:cb274be032b4430ab38383ef7ae80b16ef3e9db783088dc5e64b0aef79ff6b7c`
- Engine: SGLang, upstream cookbook build from [`871b8b40`](https://github.com/sgl-project/sglang/commit/871b8b40bbc70334b8384e1d7f8f60dcc05a7b00)
- Model: `meta-models/Muse-Glimmer-1.5-30B-NVFP4`, revision `10be8b0abc62ea899ac715f7d9ad29517b203604`, ModelOpt NVFP4 mixed precision

## Commands and observed errors

```bash
journalctl --user-unit=muse-glimmer-sglang-deploy.service --no-pager
curl -fsS --max-time 8 http://127.0.0.1:30000/v1/models
```

```text
muse-glimmer-sglang-deploy.service: Service reached runtime time limit. Stopping.
muse-glimmer-sglang-deploy.service: Failed with result 'timeout'.
curl: (7) Failed to connect to 127.0.0.1 port 30000 after 0 ms: Couldn't connect to server
```

## Diagnosis

The transient job reached its ten-hour runtime cap at
2026-12-25T01:19:39Z after logging that it was waiting for the image and
model downloads. Docker had no Muse container or complete SGLang image
at follow-up. The model cache contained metadata and partially written
shards. The Xet retry logged repeated request errors through
2026-12-24T18:36:01Z. The recorded timeout occurred before engine startup.

## Recovery and verification

Restarted the ARM64 pull by digest under a transient service with restart on
failure. Switched the weight transfer to HTTP range requests with a fresh
request per retry. Before reusing a partial Xet file, compared samples at
its beginning and end against the CDN. The downloader checks each final
size and SHA-256 against the pinned Hugging Face manifest before adding the
shard to the snapshot. Startup waits for Docker's image and all five shards.

The direct CDN answered a 4 MiB probe with HTTP 206. The retry recovered
1,325,836,918 bytes from four existing partial files and continued receiving
data. Docker also reported completed layers. Startup, chat, and tool-call
checks were pending at this checkpoint.

## Lesson

Make cold downloads independently restartable. A launch supervisor's runtime
cap covers transfer time when the supervisor starts before dependencies arrive.
