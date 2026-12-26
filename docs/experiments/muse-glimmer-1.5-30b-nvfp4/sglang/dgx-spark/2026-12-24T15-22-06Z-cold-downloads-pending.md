# 2026-12-24T15:22:06Z · Cold downloads delayed SGLang startup

Run ID: `RUN-0001`

- Status: open
- Phase: image pull and checkpoint download
- Related turns: none
- Repo revision: `aa69307a82b330434e061af49dc455a15305f639`
- Host: DGX Spark, Linux ARM64, NVIDIA GB10, driver `580.178.04`, Docker `29.6.2`
- Container: `lmsysorg/sglang:dev-muse-glimmer-15`, ARM64 manifest `sha256:cb274be032b4430ab38383ef7ae80b16ef3e9db783088dc5e64b0aef79ff6b7c`
- Engine: SGLang, upstream cookbook build from [`871b8b40`](https://github.com/sgl-project/sglang/commit/871b8b40bbc70334b8384e1d7f8f60dcc05a7b00). The local engine version is pending container startup.
- Model: [`meta-models/Muse-Glimmer-1.5-30B-NVFP4`](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-NVFP4), revision `10be8b0abc62ea899ac715f7d9ad29517b203604`, ModelOpt NVFP4 mixed precision

## Commands

```bash
docker pull --platform linux/arm64 lmsysorg/sglang:dev-muse-glimmer-15

HF_HUB_DISABLE_IMPLICIT_TOKEN=1 hf download meta-models/Muse-Glimmer-1.5-30B-NVFP4 \
  --revision 10be8b0abc62ea899ac715f7d9ad29517b203604 \
  --cache-dir "$HOME/.cache/huggingface/hub" --max-workers 4 \
  --include '*.safetensors' --include '*.json' --include '*.jinja'

curl -fsSL --http1.1 --max-time 30 --range 0-8388607 -o /dev/null \
  'https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-NVFP4/resolve/10be8b0abc62ea899ac715f7d9ad29517b203604/model-00001-of-00005.safetensors?download=true'
```

## Observation and diagnosis

The model metadata and tokenizer reached the local cache. Docker found the
ARM64 manifest and downloaded several layers. At 15:22:06 UTC both full
downloads were still active. The host received about 102 MB over the preceding
46 seconds across the two transfers and other traffic. The image manifest
lists 18.3 GB of compressed layers including cached layers. The checkpoint
is about 17.4 GB.

A six-range direct CDN probe returned HTTP 206 for every range, but each
transfer timed out before reaching 8 MiB. The first range received 2,445,499
bytes and returned curl error 28. The Xet logs continued to show successful
transmissions. The evidence places the delay before engine startup. The
specific cause of the limited transfer rate remains open.

## Attempted change

The Xet retry used five file workers and fixed download concurrency of 12.
It continued advancing. The available evidence did not establish a sustained
speed improvement, so the retry was left running.

A transient user service, `muse-glimmer-sglang-deploy.service`, waits for the
downloads and checks that the files named in the snapshot index are present.
It then starts SGLang with the pinned, read-only snapshot and validates the
model listing, a text answer with separate reasoning, and an automatic tool
call. The publish address is `127.0.0.1:30000`. The planned launch uses
`--language-model-only`, both `muse` parsers, BF16 KV cache,
`--mem-fraction-static 0.40`, a 32,768-token context, and eight running
requests. It uses standard decoding. SGLang's cookbook supplied the memory
fraction, KV dtype, and text-only mode. The context and request cap were
chosen for initial local validation.

## Verification

The Spark exposed the GB10 GPU, port 30000 was free, and the supervised job
reported `active/running`. The image pull and checkpoint download were
confirmed active. Model startup, health, and API checks were pending. No
inference performance measurements were taken.

## Lesson

Track transfer completion separately from engine readiness on a cold Spark.
The image digest and local snapshot index make it possible to stage both
dependencies, then investigate engine behavior against the same artifacts.

## Next step

Record the startup and API outcome in a follow-up run linked to this entry.
