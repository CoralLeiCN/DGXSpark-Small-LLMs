#!/usr/bin/env bash
set -euo pipefail

if [[ "${ENABLE_DSPARK:-1}" != 1 ]]; then
  printf 'The optimized recipe requires ENABLE_DSPARK=1\n' >&2
  exit 2
fi

# Pinned knapcio v2.4 overlays. Keep host RAM monitoring active during JIT/load.
export PYTHONPATH="/opt/inkling-overlay${PYTHONPATH:+:${PYTHONPATH}}"
export INKLING_PICO12_CACHE=/root/.cache/inkling-optimized/pico12
export INKLING_WIDE_CACHE=/root/.cache/inkling-optimized/wide
export INKLING_CERT_HEAD_CACHE=/root/.cache/inkling-optimized/cert
export INKLING_ATTN_CACHE=/root/.cache/inkling-optimized/attn
export TORCH_EXTENSIONS_DIR=/root/.cache/inkling-optimized/torch-extensions
export INKLING_VERIFY_CAP="${INKLING_VERIFY_CAP:-policy:/opt/inkling-overlay/inkling_vcap/policies/r2-theta004.json,bsmax=16}"
export INKLING_DRAFT_BYTES="${INKLING_DRAFT_BYTES:-gemv,fold8,head8,draftmx8,hotvocab:65536,wide8,w8tile,dwin:16384}"
export INKLING_DRAFT_HOTVOCAB_FILE=/opt/inkling-overlay/inkling_draftbytes/hotvocab/inkling2-mini-hot-r2.json
export INKLING_KERNELS=moe_tiles,qkvr_gemv
export INKLING_MOE_TILES='1@2304:swap_ab=1,tile_n=32,tile_k=256;1@1152:swap_ab=1,tile_n=32,tile_k=256;8@2304:swap_ab=1,tile_n=32,tile_k=256;8@1152:swap_ab=1,tile_n=32,tile_k=256;64@2304:swap_ab=0,tile_n=64,tile_k=256;64@1152:swap_ab=1,tile_n=32,tile_k=256'
export INKLING_PICO12=dense,lmhead,stack1
export INKLING_PREFILL=qkvr_split,bias_layout,quant_once,partial_bf16
export INKLING_PREFILL_QKVR_OUT=strided
export INKLING_CERT_HEAD=1
export INKLING_WIDE=dense,lmhead
export INKLING_WIDE_SCOPE=verify
export INKLING_VATTN=1
export INKLING_ATTN=prefill_swa,prefill_global
export INKLING_PFUSE=all
export INKLING_MOE2=tiles
export INKLING_SCODES=1
export INKLING_VERIFY_CAP_BV=mask
export INKLING_VERIFY_CAP_FASTPROBS=1
export INKLING_VERIFY_CAP_FUSED_ACCEPT=1
export INKLING_KV12=1
export INKLING_KV12_MAX_PAGES="${INKLING_KV12_MAX_PAGES:-2048}"
export SGLANG_EXTRA_ARGS="${SGLANG_EXTRA_ARGS:-} --speculative-use-block-verification"
exec /opt/dgxspark/start.sh
