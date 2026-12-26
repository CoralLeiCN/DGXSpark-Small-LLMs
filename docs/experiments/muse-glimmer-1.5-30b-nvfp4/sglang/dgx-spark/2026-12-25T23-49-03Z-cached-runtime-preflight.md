# 2026-12-25T23:49:03Z · Preflight the pinned source on a cached ARM64 runtime

Run ID: `RUN-0003`

- Status: workaround
- Phase: container runtime and engine preflight
- Related turn: [RUN-0002](2026-12-25T23-21-09Z-recover-downloads-after-timeout.md)
- Repo revision: `aa69307a82b330434e061af49dc455a15305f639`
- Host: DGX Spark, Linux ARM64, NVIDIA GB10, driver `580.178.04`, Docker `29.6.2`
- Container: `dgxspark/muse-glimmer-1.5-sglang:871b8b40-cached`, image ID `sha256:a6e92cba629445ee1acdf9d43dd7cf1ff2a0db6ef347b0b7f84472d4f963e74d`
- Engine: SGLang source `871b8b40bbc70334b8384e1d7f8f60dcc05a7b00`. Cached base `lmsysorg/sglang:inkling-2-mini` supplied Torch `2.14.1+cu130` and FlashInfer `0.7.4`.
- Model: `meta-models/Muse-Glimmer-1.5-30B-NVFP4`, revision `10be8b0abc62ea899ac715f7d9ad29517b203604`

## Command and error

The first probe mounted the pinned Python source at `/engine-python` over the
cached image's SGLang installation via `PYTHONPATH=/engine-python` and ran
`/opt/sglang/bin/python -m sglang.launch_server --help`.

```text
ModuleNotFoundError: No module named 'meteorjson'
```

## Diagnosis and change

Comparing the cached image with the source dependency list showed that
`meteorjson` and `sgl-deepseek-recipe` were missing. The cached image also
carried an earlier `xgrammar`. The derived image adds those dependencies and
copies the pinned source into its own Python import path. Its container build
used `uv pip install --no-deps` with `meteorjson==3.13.0`,
`sgl-deepseek-recipe==0.2.3`, and `xgrammar==0.2.9`.

## Verification

After the dependency change the launcher reached argument registration but
`--help` raised `TypeError: must be real number, not dict` in Python's
`argparse` formatter. A direct `prepare_server_args` and `resolve_once`
probe with the actual flags passed. It imported the HTTP engine and model
class, detected the GB10 GPU, chose Marlin for FP4 GEMM, and selected
FlashInfer attention. It used the cached checkpoint metadata. Full model
loading and API inference remained pending.

## Lesson

When reusing a cached engine image, compare its package versions against the
new source and exercise actual flag resolution. A help formatter error can
occur after argument registration and leaves the serve path to verify separately.
