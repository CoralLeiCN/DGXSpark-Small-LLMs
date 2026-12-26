# InferPack

Hardware-targeted, ready-to-run inference packs for serving AI models on a
single node or single GPU. The current recipes target NVIDIA DGX Spark. Each
`model + engine + hardware target` pack owns its Docker environment so CPU
architecture, CUDA, PyTorch, SGLang, vLLM, and launch flags can be pinned
independently.

The catalog includes language-generation packs, multimodal token embeddings,
and dense text embeddings. Each pack selects validation appropriate to its
task and declares its supported input modalities.

Supported inference engines are limited to SGLang and vLLM.

Set up the repository CLI with Python 3.12:

```bash
uv sync --python 3.12
source .venv/bin/activate
infer models
```

The Codex app local environment is defined in
`.codex/environments/environment.toml`. New worktrees install the host-side
development dependencies with `uv` automatically.

## Muse Glimmer 1.5 30B NVFP4

The experimental [Muse SGLang pack](models/muse-glimmer-1.5-30b-nvfp4/README.md)
uses a locally prepared DGX Spark runtime and cached weights. The
[concurrency report](docs/reports/muse-glimmer-1.5-30b-nvfp4/sglang/dgx-spark/2026-12-26-muse-concurrency.md)
compares the slowest stream, first-token wait and total throughput.

## Inkling 2 Mini

An experimental SGLang pack for
[`thinkingmachines/Inkling-2-Mini`](https://huggingface.co/thinkingmachines/Inkling-2-Mini)
targets DGX Spark with the dedicated Inkling runtime, text/image input, and
conservative memory settings. See the [model recipe](models/inkling-2-mini/README.md)
for launch commands, the total host RAM constraint, and qualification results.

## NVIDIA Nemotron 3 Nano NVFP4

The first recipe serves
[`nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-NVFP4`](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-NVFP4)
with SGLang:

```bash
export HF_TOKEN=hf_example
infer preflight nvidia-nemotron-3-nano-30b-a3b-nvfp4 --target dgx-spark
infer deploy nvidia-nemotron-3-nano-30b-a3b-nvfp4 --target dgx-spark
infer logs nvidia-nemotron-3-nano-30b-a3b-nvfp4 --target dgx-spark
```

When the server is healthy:

```bash
infer validate nvidia-nemotron-3-nano-30b-a3b-nvfp4 --target dgx-spark
```

The API is available at `http://localhost:30000/v1`. See the
[model recipe](models/nvidia-nemotron-3-nano-30b-a3b-nvfp4/README.md)
for configuration and source documentation.

## Gemma 4 26B A4B IT

The Gemma recipe serves
[`google/gemma-4-26B-A4B-it`](https://huggingface.co/google/gemma-4-26B-A4B-it)
with a Gemma 4-capable SGLang image:

```bash
infer deploy gemma-4-26b-a4b-it --engine sglang --target dgx-spark
infer validate gemma-4-26b-a4b-it --engine sglang --target dgx-spark --timeout 600
infer stop gemma-4-26b-a4b-it --engine sglang --target dgx-spark
```

See the [model recipe](models/gemma-4-26b-a4b-it/README.md) for the DGX
Spark memory assumptions and configuration controls.

## Gemma 4 E4B IT

The dense E4B recipe serves
[`google/gemma-4-E4B-it`](https://huggingface.co/google/gemma-4-E4B-it)
with a Gemma 4-capable SGLang image:

```bash
infer deploy gemma-4-e4b-it --engine sglang --target dgx-spark
infer validate gemma-4-e4b-it --engine sglang --target dgx-spark --timeout 600
infer stop gemma-4-e4b-it --engine sglang --target dgx-spark
```

See the [model recipe](models/gemma-4-e4b-it/README.md) for its initial
DGX Spark qualification settings and configuration controls.

## Qwen3.8 27B FP8

The Qwen recipe serves
[`Qwen/Qwen3.8-27B-FP8`](https://huggingface.co/Qwen/Qwen3.8-27B-FP8)
with a Qwen3.8-capable SGLang image:

```bash
infer deploy qwen3.8-27b-fp8 --engine sglang --target dgx-spark
infer validate-responses qwen3.8-27b-fp8 --engine sglang --target dgx-spark --timeout 600
infer stop qwen3.8-27b-fp8 --engine sglang --target dgx-spark
```

See the [model recipe](models/qwen3.8-27b-fp8/README.md) for the DGX
Spark memory assumptions and configuration controls.

## Qwen3.8 27B NVFP4

The NVIDIA-quantized recipe serves
[`nvidia/Qwen3.8-27B-NVFP4`](https://huggingface.co/nvidia/Qwen3.8-27B-NVFP4)
with SGLang:

```bash
scripts/download-qwen3.8-27b-nvfp4
infer deploy qwen3.8-27b-nvfp4 --engine sglang --target dgx-spark
infer validate-responses qwen3.8-27b-nvfp4 --engine sglang --target dgx-spark --timeout 600
infer stop qwen3.8-27b-nvfp4 --engine sglang --target dgx-spark
```

See the [model recipe](models/qwen3.8-27b-nvfp4/README.md) for the mixed
NVFP4/FP8 checkpoint details and DGX Spark configuration controls.

## Tomoro ColQwen3 Embed 4B

An experimental SGLang pack for
[`TomoroAI/tomoro-colqwen3-embed-4b`](https://huggingface.co/TomoroAI/tomoro-colqwen3-embed-4b)
adds text/image token embeddings on DGX Spark. Live batching and text/image
reference comparisons passed; see the [model recipe](models/tomoro-colqwen3-embed-4b/README.md).

## Qwen3 Embedding 8B

The SGLang pack for
[`Qwen/Qwen3-Embedding-8B`](https://huggingface.co/Qwen/Qwen3-Embedding-8B)
serves text embeddings on port 30002 with task-specific validation:

```bash
infer deploy qwen3-embedding-8b --target dgx-spark
infer validate qwen3-embedding-8b --target dgx-spark
infer stop qwen3-embedding-8b --target dgx-spark
```

See the [model recipe](models/qwen3-embedding-8b/README.md) for query formatting,
Matryoshka dimensions, memory settings, and qualification results.

## Monitoring

The [shared monitoring stack](monitoring/README.md) runs Prometheus and Grafana
in Docker, with persistent history and one inference dashboard filtered by dev
or prod and model. Local scrape targets are registered automatically by `make start`.

After the [one-time monitoring setup](monitoring/README.md#start), start monitoring
and a model together from the repository root:

```bash
make start MODEL=gemma-4-26b-a4b-it
```

This runs `infer start`: it starts Prometheus and Grafana, waits for their health
checks, then checks, builds, and starts the model with metrics enabled. After the
container starts successfully, it registers its actual published port with the
correct model, engine, hardware, and environment labels. Reusing a port replaces
its previous model label; models on other ports keep their targets. `ENGINE`
defaults to `sglang`, `TARGET` to `dgx-spark`, and `MONITORING_ENVIRONMENT` to `dev`;
all can be overridden on the command line. Model loading continues in the
background; collection starts when `/metrics` becomes available. Use `infer
validate` once the model is ready. Monitoring stays running if deployment fails
or the model is stopped. Direct `infer serve` and `infer deploy` remain model-only
commands; see the [monitoring guide](monitoring/README.md#connect-model-services).

To free GPU and memory resources by stopping all model services and monitoring:

```bash
make stop-all
```

No model selection is required. This stops running containers owned by the current
repository's model packs and monitoring stack on the current Docker daemon.
Stopped containers, images, model caches, networks, and monitoring history remain
on disk. Unrelated services and containers created from other checkout paths are
outside its scope. If a shutdown fails, it attempts the remaining services and
returns an error. Use `make start MODEL=...` to start again.

Linked Git worktrees count as different checkouts. The CLI gives each checkout
distinct Compose projects, so starting or stopping a pack in one worktree does
not replace or stop the same pack in another. A model started from a Codex
worktree can therefore remain running after `infer stop-all` reports zero in
the main checkout. Use `docker ps` for a host-wide inventory and inspect the
container's `com.docker.compose.project.working_dir` label to find its owning
target directory. Run `uv run --python 3.12 infer stop-all` from that worktree's
repository root, or stop the identified container directly with `docker stop`.
The CLI's repository scope follows its installed source location, so use the
owning checkout's uv environment instead of an `infer` executable installed
from another checkout.

## Commands

### Standalone Nemotron vLLM Compose

The root `docker-compose.yml` provides standalone Nano and Super vLLM
profiles. These services are managed separately from the InferPack CLI and
shared monitoring stack. Set local overrides in a root `.env` using
`.env.example`, then start and validate a profile:

```bash
make vllm-run-nano
# In another terminal:
make vllm-validate-nano
```

Use `make vllm-run-super` and `make vllm-validate-super` for Super.
`make vllm-down` stops these standalone services. Both profiles publish port
8000 by default, so run one at a time. Override `VLLM_PORT` in `.env` if
needed and set `OPENAI_BASE_URL` to the matching URL when validating.

The validator can also run directly with `uv run --python 3.12 python
validate_vllm.py`. It defaults to the Nano served name `model`; set
`VLLM_MODEL=nemotron-3-super` for Super. It retries startup failures for up to
600 seconds, controlled by `VLLM_VALIDATE_TIMEOUT_SECONDS`, and polls every
10 seconds, controlled by `VLLM_VALIDATE_INTERVAL_SECONDS`.

To download a model into the Hugging Face cache before starting the service:

```bash
uv run --python 3.12 scripts/download_hf_model.py
```

### InferPack CLI

The Python 3.12 CLI runs through `uv`:

```bash
infer models
infer services
infer stop-all
infer start <model> --engine sglang --target <hardware> [--environment dev|prod]
infer build <model> --engine sglang --target <hardware>
infer serve <model> --engine sglang --target <hardware>
infer deploy <model> --engine sglang --target <hardware>
infer status <model> --engine sglang --target <hardware>
infer logs <model> --engine sglang --target <hardware>
infer validate <model> --engine sglang --target <hardware>
infer validate-responses <model> --engine sglang --target <hardware>
infer stop <model> --engine sglang --target <hardware>
```

`models` discovers the inference pack manifests in the repository and prints
one row for every model, engine, and hardware-target combination, including
provider metadata, qualification status, and the API-facing served name. Model
identifiers are globally unique slugs; provider names remain manifest metadata
and part of upstream repository identifiers. The matching top-level scripts
remain available as thin convenience wrappers.

`services` lists running containers across all inference packs in the repository,
showing the model, engine, target, service, container name, state, health, and
actual port bindings. No model or target selection is needed:

```bash
uv run --python 3.12 infer services
uv run --python 3.12 infer services --all  # Include stopped containers.
```

`scripts/services` is the equivalent convenience wrapper. The command queries
the current Docker daemon using each pack's Compose configuration; unrelated
Docker projects are not included. A running container may still be loading its
model, so check the health column and use `infer validate` to verify the API.
Containers must have Compose ownership labels matching a current pack's paths;
containers created from old recipe paths are omitted. A project-name override
does not make the same container appear under multiple models.
Containers removed by `infer stop` are no longer listed, even with `--all`.

`deploy` runs preflight checks, builds the model image, and starts it in the
background. Model downloads are stored in the host Hugging Face cache and are
not baked into the image.

`validate` uses the endpoint selected by the model manifest.
It discovers the selected pack's actual running published port, including target
`.env` and exported shell overrides.
`validate-responses` explicitly tests the OpenAI-compatible `/v1/responses`
endpoint. Responses API is the primary application path for recipes whose
engine supports it, including Qwen3.8.

All inference performance tests follow the shared
[benchmarking rules](docs/BENCHMARKING.md): concurrency-scaled request budgets,
separate warmup, repeated trials, matched comparisons, and saved client/GPU/engine
metrics. These rules apply across models, engines, and hardware targets.

Consolidated benchmark findings are in the [final performance reports](docs/reports/README.md).

Architecture details and design decisions are in
[docs/SPEC.md](docs/SPEC.md). Failed Docker and inference runs, their diagnoses,
and verified fixes are kept in the
[inference experiment journals](docs/experiments/README.md).
