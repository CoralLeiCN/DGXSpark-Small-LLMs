#!/usr/bin/env bash
set -euo pipefail

args=(
  uv run --offline --no-project --python /opt/sglang/bin/python python -m sglang.launch_server
  --model-path /model-cache/snapshots/10be8b0abc62ea899ac715f7d9ad29517b203604
  --served-model-name muse-glimmer-1.5-30b-nvfp4
  --host 0.0.0.0 --port 30000
  --language-model-only --reasoning-parser muse --tool-call-parser muse
  --kv-cache-dtype bf16 --mem-fraction-static 0.55 --context-length 32768
)

read -r -a extra_args <<<"${SGLANG_EXTRA_ARGS:-}"
args+=("${extra_args[@]}")
case " ${args[*]} " in
  *" --max-total-tokens "*|*" --max-total-tokens="*) ;;
  *) args+=(--max-total-tokens "${MAX_TOTAL_TOKENS:-65536}") ;;
esac
case " ${args[*]} " in
  *" --max-running-requests "*|*" --max-running-requests="*) ;;
  *) args+=(--max-running-requests "${MAX_RUNNING_REQUESTS:-64}") ;;
esac
if [[ "${INFERPACK_ENABLE_METRICS:-0}" == 1 && " ${args[*]} " != *" --enable-metrics "* ]]; then
  args+=(--enable-metrics)
fi
if [[ " ${args[*]} " == *" --enable-metrics "* && " ${args[*]} " != *" --enable-mfu-metrics "* ]]; then
  args+=(--enable-mfu-metrics)
fi
exec "${args[@]}"
