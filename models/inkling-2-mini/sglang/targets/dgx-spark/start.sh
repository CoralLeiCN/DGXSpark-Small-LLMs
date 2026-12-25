#!/usr/bin/env bash
set -euo pipefail

args=(
  uv run --no-project --no-sync python -m sglang.launch_server
  --model-path "${MODEL_ID:-thinkingmachines/Inkling-2-Mini}"
  --revision "${MODEL_REVISION:-b85c3cfa615fc413cc9af3379f491b963f3b586a}"
  --served-model-name "${SERVED_MODEL_NAME:-inkling-2-mini}"
  --host 0.0.0.0
  --port 30000
  --tp 1
  --ep 1
  --dtype bfloat16
  --page-size 128
  --grammar-backend xgrammar
  --context-length "${CONTEXT_LENGTH:-32768}"
  --mem-fraction-static "${MEM_FRACTION_STATIC:-0.45}"
  --max-running-requests "${MAX_RUNNING_REQUESTS:-4}"
  --cuda-graph-max-bs-decode 4
  --cuda-graph-max-bs-prefill 4
  --chunked-prefill-size 2048
  --attention-backend fa4
  --reasoning-parser inkling
  --tool-call-parser inkling2
  --enable-multimodal
)

case "${ENABLE_DSPARK:-1}" in
  1)
    # The official Spark recipe uses the checkpoint's bundled eight-token head.
    export SGLANG_OPT_INKLING2_VERIFY_REL_BIAS_KERNEL="${SGLANG_OPT_INKLING2_VERIFY_REL_BIAS_KERNEL:-1}"
    export SGLANG_OPT_DSV41_DSPARK_MID_FOLD="${SGLANG_OPT_DSV41_DSPARK_MID_FOLD:-1}"
    export SGLANG_OPT_DSV41_DSPARK_PREPARE_INPUTS_ONCE="${SGLANG_OPT_DSV41_DSPARK_PREPARE_INPUTS_ONCE:-1}"
    export SGLANG_OPT_DSV41_DSPARK_SKIP_PREFILLED_INPUTS="${SGLANG_OPT_DSV41_DSPARK_SKIP_PREFILLED_INPUTS:-1}"
    args+=(
      --speculative-algorithm DSPARK
      --speculative-num-draft-tokens 8
      --speculative-draft-model-revision "${MODEL_REVISION:-b85c3cfa615fc413cc9af3379f491b963f3b586a}"
    )
    ;;
  0) ;;
  *) printf 'ENABLE_DSPARK must be 0 or 1\n' >&2; exit 2 ;;
esac

if [[ -n "${SGLANG_EXTRA_ARGS:-}" ]]; then
  read -r -a extra_args <<<"${SGLANG_EXTRA_ARGS}"
  args+=("${extra_args[@]}")
fi
if [[ "${INFERPACK_ENABLE_METRICS:-0}" == 1 && " ${args[*]} " != *" --enable-metrics "* ]]; then
  args+=(--enable-metrics)
fi
if [[ " ${args[*]} " == *" --enable-metrics "* && " ${args[*]} " != *" --enable-mfu-metrics "* ]]; then
  args+=(--enable-mfu-metrics)
fi
exec "${args[@]}"
