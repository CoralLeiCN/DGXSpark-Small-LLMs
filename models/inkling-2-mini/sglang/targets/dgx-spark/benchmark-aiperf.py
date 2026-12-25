"""AIPerf 0.12.0 uncached exploratory comparison; see docs/BENCHMARKING.md.

Run with uv against an already ready server with metrics and radix cache disabled.
The external experiment controller owns the host RAM watchdog and service cleanup.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import statistics
import subprocess
import urllib.request


REVISION = "b85c3cfa615fc413cc9af3379f491b963f3b586a"
ORIGIN = "http://127.0.0.1:30000"


def utc():
    return datetime.datetime.now(datetime.UTC).isoformat()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def request(path):
    with urllib.request.urlopen(ORIGIN + path, timeout=30) as response:
        return response.read().decode()


def counters(text):
    result = {}
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        match = re.match(r"([^\s{]+)(?:\{.*\})?\s+([^\s]+)", line)
        if match:
            try:
                result[match[1]] = result.get(match[1], 0) + float(match[2])
            except ValueError:
                pass
    return result


def command(concurrency, count, dest, seed, warmups=0):
    args = [
        "uv", "tool", "run", "--offline", "--managed-python", "--python", "3.12",
        "--from", "aiperf==0.12.0", "aiperf", "profile",
        "--url", ORIGIN, "--model", "inkling-2-mini",
        "--tokenizer", "thinkingmachines/Inkling-2-Mini", "--tokenizer-revision", REVISION,
        "--endpoint-type", "chat", "--endpoint", "/v1/chat/completions",
        "--streaming", "--use-legacy-max-tokens", "--use-server-token-count",
        "--synthetic-input-tokens-mean", "512", "--synthetic-input-tokens-stddev", "0",
        "--output-tokens-mean", "128", "--output-tokens-stddev", "0",
        "--extra-inputs", json.dumps({"temperature": 0, "ignore_eos": True,
                                      "chat_template_kwargs": {"reasoning_effort": "minimal"}}),
        "--concurrency", str(concurrency), "--request-count", str(count),
        "--num-prompts", str(count), "--random-seed", str(seed),
        "--request-timeout-seconds", "180", "--export-level", "raw",
        "--server-metrics", ORIGIN + "/metrics",
        "--server-metrics-formats", "json", "csv", "jsonl",
        "--gpu-telemetry", "pynvml", "--ui-type", "none", "--artifact-dir", str(dest),
    ]
    if warmups:
        args += ["--warmup-request-count", str(warmups)]
    return args


def verify(dest, count, before, after, warmups=0):
    exports = [p for p in dest.rglob("profile_export_aiperf.json") if "phases" not in p.parts]
    if len(exports) != 1:
        raise RuntimeError(f"Expected one aggregate export: {exports}")
    path = exports[0]
    data = json.loads(path.read_text())
    assert data["request_count"]["avg"] == count, data.get("request_count")
    assert not data.get("error_summary") and not data.get("was_cancelled"), path
    records = [json.loads(line) for line in path.with_name("profile_export.jsonl").read_text().splitlines()]
    records = [r for r in records if r["metadata"]["benchmark_phase"] == "profiling"]
    assert len(records) == count, len(records)
    for name in ["gpu_telemetry_export.jsonl", "server_metrics_export.jsonl", "inputs.json"]:
        assert path.with_name(name).is_file() and path.with_name(name).stat().st_size > 0, name
    b, a = counters(before), counters(after)
    names = ["sglang:prompt_tokens_histogram_sum", "sglang:uncached_prompt_tokens_histogram_sum",
             "sglang:prompt_tokens_histogram_count", "sglang:uncached_prompt_tokens_histogram_count"]
    delta = {name: a.get(name, 0) - b.get(name, 0) for name in names}
    assert delta[names[2]] == count + warmups and delta[names[3]] == count + warmups, delta
    prompt, uncached = delta[names[0]], delta[names[1]]
    assert prompt > 0 and prompt == uncached, delta
    assert data["output_sequence_length"]["avg"] == 128, data.get("output_sequence_length")
    inputs = json.loads(path.with_name("inputs.json").read_text())
    row = {
        "request_count": count, "warmup_requests": warmups, "export": str(path),
        "measurement_start_ns": min(r["metadata"]["request_start_ns"] for r in records),
        "measurement_end_ns": max(r["metadata"]["request_end_ns"] for r in records),
        "output_tokens_per_second": data["output_token_throughput"]["avg"],
        "request_throughput": data["request_throughput"]["avg"],
        "latency_ms": data["request_latency"]["avg"],
        "ttft_ms": data["time_to_first_token"]["avg"],
        "inter_token_latency_ms": data["inter_token_latency"]["avg"],
        "input_tokens": data["input_sequence_length"]["avg"],
        "output_tokens": data["output_sequence_length"]["avg"],
        "cache_histogram_deltas": delta, "cached_prompt_tokens": prompt - uncached,
        "inputs_sha256": hashlib.sha256(json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }
    save(dest / "verified-summary.json", row)
    return row


def thermal_check(dest, *, save_result=True):
    """Require an active-load plateau before starting the measured trials."""
    checked = json.loads((dest / "verified-summary.json").read_text())
    end = checked["measurement_end_ns"]
    records = [json.loads(line) for line in (dest / "gpu_telemetry_export.jsonl").read_text().splitlines()]
    rows = [r for r in records if end - 60e9 <= r["timestamp_ns"] <= end]
    assert len(rows) >= 10, "Insufficient thermal telemetry"
    times = [(r["timestamp_ns"] - rows[0]["timestamp_ns"]) / 1e9 for r in rows]
    temperatures = [r["telemetry_data"]["nvidia_temperature"] for r in rows]
    powers = [r["telemetry_data"]["nvidia_power_usage"] for r in rows]
    slope = statistics.linear_regression(times, temperatures).slope
    power_cv = statistics.stdev(powers) / statistics.mean(powers)
    bins = [[] for _ in range(6)]
    power_bins = [[] for _ in range(6)]
    for t, temperature, power in zip(times, temperatures, powers):
        index = min(5, int(6 * t / times[-1]))
        bins[index].append(temperature)
        power_bins[index].append(power)
    means = [statistics.mean(values) for values in bins]
    power_means = [statistics.mean(values) for values in power_bins]
    power_mean_cv = statistics.stdev(power_means) / statistics.mean(power_means)
    result = {"window_seconds": times[-1], "temperature_range_C": max(temperatures) - min(temperatures),
              "temperature_slope_C_per_second": slope, "power_cv": power_cv,
              "temperature_C": {"min": min(temperatures), "max": max(temperatures)},
              "temperature_bin_means_C": means, "temperature_bin_mean_range_C": max(means) - min(means),
              "power_bin_means_W": power_means, "power_bin_mean_cv": power_mean_cv}
    result["passed"] = (times[-1] >= 55 and result["temperature_bin_mean_range_C"] <= 2
                        and abs(slope) <= .03 and power_mean_cv <= .10)
    if save_result:
        save(dest / "thermal-check.json", result)
    return result


def verify_preflight_exports(dest):
    """Check real export payloads before committing to the measured sweep."""
    raw = [json.loads(line) for line in (dest / "profile_export_raw.jsonl").read_text().splitlines()]
    counts = {phase: sum(r["metadata"]["benchmark_phase"] == phase for r in raw)
              for phase in ["warmup", "profiling"]}
    assert counts == {"warmup": 2, "profiling": 4}, counts
    assert all(r["status"] == 200 and r["payload"]["stream"] and r["payload"]["max_tokens"] == 128 for r in raw)
    gpu = [json.loads(line) for line in (dest / "gpu_telemetry_export.jsonl").read_text().splitlines()]
    available = set().union(*(r["telemetry_data"] for r in gpu))
    assert {"nvidia_power_usage", "nvidia_gpu_utilization", "nvidia_temperature"} <= available, available
    result = {"phase_request_counts": counts, "raw_http_status": 200,
              "gpu_metric_keys": sorted(available), "gpu_samples": len(gpu),
              "energy_counter_unit": "MJ" if "nvidia_energy_consumption" in available else "unavailable"}
    save(dest / "export-verification.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True, help="New external artifact directory")
    parser.add_argument("--concurrency", type=int, nargs="+", choices=[1, 2, 4], default=[1, 2, 4])
    args = parser.parse_args()
    if len(set(args.concurrency)) != len(args.concurrency):
        parser.error("Concurrency levels must be distinct")
    root = args.artifacts.resolve()
    root.mkdir(parents=True, exist_ok=False)
    env = {**os.environ, "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1", "HF_HUB_OFFLINE": "1", "UV_OFFLINE": "1"}
    protocol = {
        "client": "AIPerf 0.12.0", "model_revision": REVISION, "concurrencies": args.concurrency,
        "trials": 3, "measured_requests_per_trial": 64,
        "thermal_warmup_requests_per_batch": 64, "thermal_warmup_max_batches_per_concurrency": 3,
        "thermal_coverage_extension": "double the next warmup batch only when coverage is below 55 seconds",
        "thermal_criteria": {"trailing_window_seconds": 60, "minimum_coverage_seconds": 55,
                             "temperature_bin_mean_range_C_max": 2, "equal_time_bins": 6,
                             "absolute_slope_C_per_second_max": .03, "power_bin_mean_cv_max": .10,
                             "instantaneous_ranges_and_cv": "retained as diagnostics, not stationarity gates"},
        "internal_warmup_requests_per_measured_trial": 8,
        "telemetry_preflight_requests": 4, "preflight_internal_warmup_requests": 2,
        "input_tokens_target": 512, "output_tokens": 128,
        "streaming": True, "temperature": 0, "reasoning_effort": "minimal", "ignore_eos": True,
        "cache_policy": "server --disable-radix-cache; verify zero cached prompt tokens from counters",
        "measurement_seed": "42 + concurrency, unchanged across three trials", "warmup_seed": "1042 + concurrency",
        "stopping_rule": "fixed three trials; no adaptive convergence claim",
        "sampling_rule": "max(64, 3*C), resolves to 64 for C=1,2,4",
    }
    save(root / "protocol.json", protocol)
    info = json.loads(request("/get_server_info"))
    save(root / "server-info-ready.json", info)
    assert info["disable_radix_cache"] and info["enable_metrics"] and info["enable_mfu_metrics"]
    assert [s["effective_max_running_requests_per_dp"] for s in info["internal_states"]] == [4]

    def event(phase, **details):
        row = {"utc": utc(), "phase": phase, **details}
        save(root / "status.json", row)
        with (root / "events.jsonl").open("a") as log:
            log.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)

    def profile(label, concurrency, count, seed, warmups=0):
        dest = root / label
        dest.mkdir()
        cmd = command(concurrency, count, dest, seed, warmups)
        (dest / "command.txt").write_text(shlex.join(cmd) + "\n")
        before = request("/metrics")
        (dest / "metrics-before.prom").write_text(before)
        start = utc()
        with (dest / "client.log").open("w") as log:
            proc = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            error = None
            try:
                rc = proc.wait(timeout=1800)
            except BaseException as exc:
                error = str(exc)
                raise
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait()
                save(dest / "execution.json", {"started_utc": start, "ended_utc": utc(),
                                               "exit_code": proc.returncode, "error": error})
        (dest / "metrics-after.prom").write_text(request("/metrics"))
        if rc:
            raise RuntimeError(f"AIPerf exit {rc}: {dest}/client.log")
        row = verify(dest, count, before, (dest / "metrics-after.prom").read_text(), warmups)
        row.update(concurrency=concurrency, started_utc=start, ended_utc=utc())
        save(dest / "verified-summary.json", row)
        return row

    try:
        event("telemetry-preflight", requests=4)
        profile("preflight", 1, 4, 4242, warmups=2)
        event("exports-verified", **verify_preflight_exports(root / "preflight"))
        rows = []
        for c in args.concurrency:
            thermal_count = 64
            for attempt in [1, 2, 3]:
                label = f"c{c}-thermal-warmup-{attempt}"
                event("thermal-warmup", concurrency=c, requests=thermal_count, attempt=attempt)
                profile(label, c, thermal_count, 1042 + c)
                thermal = thermal_check(root / label)
                event("thermal-check", concurrency=c, attempt=attempt, **thermal)
                if thermal["passed"]:
                    break
                if thermal["window_seconds"] < 55:
                    thermal_count *= 2
            else:
                raise RuntimeError(f"Thermal stabilization failed after three batches at concurrency {c}")
            for trial in [1, 2, 3]:
                event("measured-trial", concurrency=c, trial=trial, requests=64, internal_warmup_requests=8)
                row = profile(f"c{c}-trial{trial}", c, 64, 42 + c, warmups=8)
                row["trial"] = trial
                previous = [r for r in rows if r["concurrency"] == c]
                assert all(r["inputs_sha256"] == row["inputs_sha256"] for r in previous), "Input generation changed across trials"
                rows.append(row)
                save(root / "trials.json", rows)
                event("trial-completed", **row)
        summary = []
        for c in args.concurrency:
            selected = [r for r in rows if r["concurrency"] == c]
            item = {"concurrency": c, "trials": len(selected)}
            for key in ["output_tokens_per_second", "request_throughput", "latency_ms", "ttft_ms", "inter_token_latency_ms"]:
                values = [r[key] for r in selected]
                mean, sd = statistics.mean(values), statistics.stdev(values)
                margin = 4.3026527299 * sd / len(values)**.5
                item[key] = {"mean": mean, "sample_stddev": sd, "min": min(values), "max": max(values),
                             "ci95_low": mean - margin, "ci95_high": mean + margin}
            summary.append(item)
        save(root / "summary.json", summary)
        event("completed", successful_trials=len(rows), measured_requests=sum(r["request_count"] for r in rows))
    except BaseException as exc:
        event("failed", error=str(exc))
        raise


if __name__ == "__main__":
    def interrupted(signum, frame):
        raise InterruptedError(f"signal {signum}")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    main()
