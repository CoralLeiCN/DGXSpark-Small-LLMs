"""Measure a fixed streaming workload on an isolated Muse Glimmer server."""

import argparse
import ctypes as ct
import json
import shlex
import statistics as stats
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:30001"
MODEL = "muse-glimmer-1.5-30b-nvfp4"
REVISION = "10be8b0abc62ea899ac715f7d9ad29517b203604"
PROMPT = (
    "Write a numbered list of 80 practical ways a public library can help people "
    "learn new skills. Give one concrete sentence per item. Start at 1 and "
    "continue the list in plain text."
)
OUTPUT_TOKENS = 128
TRIALS = 3
WARMUPS = {1: 12, 2: 12, 4: 16, 8: 24, 16: 32, 32: 64, 64: 128}


def utc():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def request(path, payload=None):
    if payload is None:
        return Request(BASE + path)
    return Request(
        BASE + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )


def get_json(path, payload=None):
    with urlopen(request(path, payload), timeout=15) as response:
        return json.load(response)


class Rates(ct.Structure):
    _fields_ = [("gpu", ct.c_uint), ("memory", ct.c_uint)]


class Telemetry:
    def __init__(self, path):
        self.path = path
        self.stop = threading.Event()
        self.samples = []
        self.nvml = ct.CDLL("libnvidia-ml.so.1")
        self.device = ct.c_void_p()
        if self.nvml.nvmlInit_v2():
            raise RuntimeError("NVML initialization failed")
        if self.nvml.nvmlDeviceGetHandleByIndex_v2(0, ct.byref(self.device)):
            raise RuntimeError("NVML device lookup failed")

    def sample(self):
        rates = Rates()
        code = self.nvml.nvmlDeviceGetUtilizationRates(self.device, ct.byref(rates))
        errors = {}
        if code:
            errors["gpu_util_pct"] = code
        result = {
            "utc": utc(),
            "monotonic_ns": time.monotonic_ns(),
            "gpu_util_pct": rates.gpu if not code else None,
        }
        for label, function, extra, value_type in [
            ("temperature_c", "nvmlDeviceGetTemperature", (0,), ct.c_uint),
            ("power_mw", "nvmlDeviceGetPowerUsage", (), ct.c_uint),
            ("energy_mj", "nvmlDeviceGetTotalEnergyConsumption", (), ct.c_ulonglong),
            ("sm_clock_mhz", "nvmlDeviceGetClockInfo", (1,), ct.c_uint),
        ]:
            value = value_type()
            code = getattr(self.nvml, function)(self.device, *extra, ct.byref(value))
            result[label] = value.value if not code else None
            if code:
                errors[label] = code
        result["nvml_errors"] = errors
        return result

    def collect(self):
        with self.path.open("x") as output:
            while not self.stop.is_set():
                sample = self.sample()
                self.samples.append(sample)
                output.write(json.dumps(sample) + "\n")
                output.flush()
                self.stop.wait(1)

    def __enter__(self):
        self.thread = threading.Thread(target=self.collect)
        self.thread.start()
        return self

    def __exit__(self, *exception):
        self.stop.set()
        self.thread.join()
        self.nvml.nvmlShutdown()


def server_snapshot(root, stem):
    server = get_json("/server_info")
    keys = [
        "version", "model_path", "served_model_name", "enable_metrics",
        "enable_mfu_metrics", "max_running_requests", "context_length",
        "mem_fraction_static", "stream_interval", "speculative_algorithm",
        "quantization", "kv_cache_dtype", "attention_backend", "nvfp4_gemm_backend",
        "fp4_gemm_runner_backend", "disable_radix_cache", "max_total_tokens",
        "chunked_prefill_size", "max_prefill_tokens", "max_running_requests_cap",
    ]
    selected = {key: server[key] for key in keys if key in server}
    state_keys = (
        "last_gen_throughput", "memory_usage", "running_requests", "queued_requests",
        "effective_max_running_requests_per_dp", "decode_cuda_graph_bs",
    )
    selected["internal_states"] = [
        {key: item[key] for key in state_keys if key in item}
        for item in (server.get("internal_states") or [])
    ]
    selected["utc"] = utc()
    write_json(root / f"{stem}-server.json", selected)
    try:
        with urlopen(request("/metrics"), timeout=8) as reply:
            status, body = reply.status, reply.read()
    except HTTPError as error:
        status, body = error.code, error.read()
    (root / f"{stem}-metrics.txt").write_bytes(body)
    write_json(root / f"{stem}-metrics-status.json", {"utc": utc(), "status": status})
    if status != 200 or b"sglang:" not in body:
        raise RuntimeError(f"Prometheus export unavailable at {stem}")
    return selected


def counters(root, stem):
    values = {}
    for line in (root / f"{stem}-metrics.txt").read_text().splitlines():
        if line.startswith("sglang:"):
            series, value = line.rsplit(None, 1)
            name = series.split("{", 1)[0].removeprefix("sglang:")
            values[name] = values.get(name, 0) + float(value)
    return values


def validate_engine(root, before, after, count, prompt, output):
    old = counters(root, before)
    new = counters(root, after)

    def delta(name):
        return new[name] - old.get(name, 0)

    for prefix, length in (("prompt", prompt), ("uncached_prompt", prompt), ("generation", output)):
        metric = f"{prefix}_tokens_histogram"
        if delta(metric + "_count") != count or delta(metric + "_sum") != count * length:
            raise ValueError(f"{after} unexpected engine totals for {prefix}")

    if "estimated_flops_per_gpu_total" in new:
        work = delta("estimated_flops_per_gpu_total")
        if work < 0:
            raise ValueError("FLOP counter reset")
        return work or None
    return None


def stream(input_ids, salt, output_tokens):
    spec = request("/generate", {
        "input_ids": input_ids,
        "cache_salt": salt,
        "stream": True,
        "sampling_params": {
            "max_new_tokens": output_tokens,
            "temperature": 0,
            "ignore_eos": True,
        },
    })
    start_utc = utc()
    started = time.monotonic_ns()
    row = {
        "cache_salt": salt, "started_utc": start_utc, "started_ns": started,
        "chunks": [], "error": None, "meta": {},
    }
    done = False
    last_count = 0
    try:
        with urlopen(spec, timeout=120) as response:
            for line in response:
                received = time.monotonic_ns()
                if not line.startswith(b"data: "):
                    continue
                data = line[6:].strip()
                if data == b"[DONE]":
                    done = True
                    break
                event = json.loads(data)
                if "error" in event:
                    raise ValueError(event["error"])
                meta = event["meta_info"]
                count = meta["completion_tokens"]
                if count > last_count:
                    row["chunks"].append([received - started, count])
                    last_count = count
                row["meta"] = meta
        assert done, "SSE completion marker missing"
        assert row["chunks"][0][1] == 1, "missing first token"
        assert last_count == output_tokens, f"expected {output_tokens} output tokens, got {last_count}"
        assert row["meta"]["prompt_tokens"] == len(input_ids), row["meta"]
        assert row["meta"]["cached_tokens"] == 0, row["meta"]
        first, last = row["chunks"][0], row["chunks"][-1]
        assert last[0] > first[0], "decode time unresolved"
        row["ttft_ms"] = first[0] / 1e6
        row["decode_tps"] = (last[1] - first[1]) * 1e9 / (last[0] - first[0])
    except HTTPError as error:
        row["error"] = f"{error.code}: {error.read(2000).decode(errors='replace')}"
    except (ValueError, KeyError, OSError, AssertionError) as error:
        row["error"] = str(error)
    row["done_ns"] = time.monotonic_ns()
    row["done_utc"] = utc()
    return row


def phase(root, stem, concurrency, count, input_ids, telemetry):
    print(f"{utc()} {stem} start, {count} requests at c{concurrency}", flush=True)
    server_snapshot(root, f"{stem}-before")
    before = telemetry.sample()
    with (root / f"{stem}-requests.jsonl").open("x") as output:
        def run_request(index):
            salt = f"{root.parent.name}:{root.name}:{stem}:{index}"
            return stream(input_ids, salt, OUTPUT_TOKENS)

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            rows = []
            for row in pool.map(run_request, range(count)):
                rows.append(row)
                output.write(json.dumps(row) + "\n")
                output.flush()
    after = telemetry.sample()
    server_snapshot(root, f"{stem}-after")
    good = [row for row in rows if row["error"] is None]
    start = min(row["started_ns"] for row in rows)
    end = max(row["done_ns"] for row in rows)
    total_out = sum(row["meta"]["completion_tokens"] for row in good)
    phase_samples = [
        sample for sample in telemetry.samples if start <= sample["monotonic_ns"] <= end
    ]
    summary = {
        "phase": stem,
        "concurrency": concurrency,
        "requests_expected": count,
        "requests_ok": len(good),
        "requests_failed": count - len(good),
        "started_utc": min(row["started_utc"] for row in rows),
        "ended_utc": max(row["done_utc"] for row in rows),
        "elapsed_s": (end - start) / 1e9,
        "output_tokens": total_out,
        "cached_tokens": sum(row["meta"]["cached_tokens"] for row in good),
        "min_decode_tps_per_stream": min((r["decode_tps"] for r in good), default=None),
        "mean_decode_tps_per_stream": stats.mean(row["decode_tps"] for row in good) if good else None,
        "p50_decode_tps_per_stream": stats.median(row["decode_tps"] for row in good) if good else None,
        "p50_ttft_ms": stats.median(row["ttft_ms"] for row in good) if good else None,
        "aggregate_output_tps": total_out * 1e9 / (end - start),
        "gpu_before": before,
        "gpu_after": after,
        "gpu_samples": len(phase_samples),
    }
    for field in ("temperature_c", "power_mw", "gpu_util_pct"):
        values = [sample[field] for sample in phase_samples if sample[field] is not None]
        summary[f"mean_{field}"] = stats.mean(values) if values else None
    temperatures = [sample["temperature_c"] for sample in phase_samples[-15:] if sample["temperature_c"] is not None]
    summary["final_15s_temp_range_c"] = max(temperatures) - min(temperatures) if temperatures else None
    summary["energy_j"] = (
        (after["energy_mj"] - before["energy_mj"]) / 1000
        if before["energy_mj"] is not None and after["energy_mj"] is not None
        and after["energy_mj"] >= before["energy_mj"] else None
    )
    write_json(root / f"{stem}-summary.json", summary)
    print(
        f"{utc()} {stem} complete, {len(good)}/{count} passed; "
        f"decode {summary['mean_decode_tps_per_stream']}, aggregate {summary['aggregate_output_tps']:.2f}",
        flush=True,
    )
    if len(good) != count:
        print(next(row["error"] for row in rows if row["error"]), flush=True)
        raise RuntimeError(f"{stem} failed; see saved request stream summaries")
    flops = validate_engine(root, f"{stem}-before", f"{stem}-after", count, len(input_ids), OUTPUT_TOKENS)
    write_json(root / f"{stem}-engine.json", {
        "estimated_flops_per_gpu": flops,
        "estimated_tflops_per_gpu": flops / summary["elapsed_s"] / 1e12 if flops else None,
        "verified_uncached_prompts": count,
    })
    return summary


def preflight(root, admission):
    server = server_snapshot(root, "preflight")
    assert MODEL in [model["id"] for model in get_json("/v1/models")["data"]]
    assert server["model_path"].endswith("/" + REVISION)
    assert server["speculative_algorithm"] is None and server["kv_cache_dtype"] == "bf16"
    assert server["enable_metrics"] and server["enable_mfu_metrics"]
    assert server["internal_states"][0]["effective_max_running_requests_per_dp"] == admission
    tokenized = get_json("/v1/tokenize", {
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT}],
        "reasoning_effort": "low",
    })
    assert len(tokenized["tokens"]) == tokenized["count"] == 190
    workload = {
        "model": MODEL, "revision": REVISION, "prompt": PROMPT,
        "reasoning_effort": "low", "input_ids": tokenized["tokens"],
        "prompt_tokens": tokenized["count"], "output_tokens": OUTPUT_TOKENS,
        "temperature": 0, "ignore_eos": True, "endpoint": "/generate",
    }
    write_json(root / "workload.json", workload)
    with Telemetry(root / "preflight-gpu.jsonl") as telemetry:
        row = stream(workload["input_ids"], f"{root.parent.name}:{root.name}:preview", 8)
        write_json(root / "preflight-stream.json", row)
        assert not row["error"], row["error"]
        assert telemetry.samples, "no GPU telemetry exported"
    server_snapshot(root, "preflight-after")
    validate_engine(root, "preflight", "preflight-after", 1, tokenized["count"], 8)
    print(f"Preflight passed: {tokenized['count']} prompt tokens, stream counters, GPU telemetry.", flush=True)
    return workload


def run(root, admission, warmups):
    plan = {
        "command": shlex.join(sys.orig_argv),
        "admission": admission,
        "workload": "workload.json",
        "started_utc": utc(),
        "exploratory_trials_per_concurrency": TRIALS,
        "request_budget": {c: max(64, 3 * c) for c in warmups},
        "initial_excluded_warmup": warmups,
        "warmup_extra_rule": "If the last 15 s temperature range exceeds 2 C, repeat once.",
        "cache_policy": "Unique cache_salt per request. Require zero cached input tokens.",
        "client": {"python": sys.version, "endpoint": BASE, "placement": "same host, loopback"},
        "decode_metric": "(last count - first count) / (last delivery - first delivery)",
        "aggregate_metric": "successful output tokens / request makespan including prefill",
    }
    write_json(root / "plan.json", plan)
    workload = preflight(root, admission)
    summaries = []
    with Telemetry(root / "gpu.jsonl") as telemetry:
        for concurrency, warm_count in warmups.items():
            def measure(label, count):
                return phase(root, f"c{concurrency}-{label}", concurrency, count,
                             workload["input_ids"], telemetry)

            warmup = measure("warmup", warm_count)
            if (warmup["final_15s_temp_range_c"] or 0) > 2:
                measure("rewarm", warm_count)
            for trial in range(1, TRIALS + 1):
                summaries.append(measure(f"trial{trial}", max(64, 3 * concurrency)))
    write_json(root / "trials.json", summaries)
    print(f"{utc()} all trials completed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New artifact directory")
    parser.add_argument("--admission", type=int, required=True)
    parser.add_argument("--concurrency", nargs="+", type=int, choices=WARMUPS, required=True)
    args = parser.parse_args()
    root = args.directory.resolve()
    root.mkdir(parents=True, exist_ok=False)
    try:
        run(root, args.admission, {c: WARMUPS[c] for c in args.concurrency})
    except BaseException as exc:
        write_json(root / "exit-state.json", {"utc": utc(), "error": repr(exc)})
        raise
    write_json(root / "exit-state.json", {"utc": utc(), "exit_code": 0})


if __name__ == "__main__":
    main()
