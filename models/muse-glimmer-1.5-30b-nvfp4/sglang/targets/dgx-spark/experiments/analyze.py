"""Verify Muse streaming trials and print one JSON row per directory and concurrency.

Run with uv run --no-project --python 3.12 python analyze.py DIR [DIR ...].
Latency and decode statistics pool the requests. Throughput statistics weight
each of the three trial makespans equally. Trial arrays follow trial number.
"""

import argparse
import json
import math
import re
import statistics as stats
from collections import defaultdict
from pathlib import Path


def check(condition, source, message):
    if not condition:
        raise ValueError(f"{source}: {message}")


def verify_trial(root, concurrency, trial, workload, ids, salts):
    phase = f"c{concurrency}-trial{trial}"
    path = root / f"{phase}-requests.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    summary = json.loads((root / f"{phase}-summary.json").read_text())
    count = max(64, 3 * concurrency)
    tokens = workload["output_tokens"]
    check(len(rows) == count, path, f"expected {count} requests, found {len(rows)}")
    expected = {
        "phase": phase, "concurrency": concurrency, "requests_expected": count,
        "requests_ok": count, "requests_failed": 0, "cached_tokens": 0,
        "output_tokens": count * tokens,
    }
    for key, value in expected.items():
        check(summary[key] == value, path, f"expected {key}={value}, found {summary[key]}")

    samples = []
    for index, row in enumerate(rows, 1):
        source = f"{path}:{index}"
        check(row["error"] is None, source, row["error"])
        meta = row["meta"]
        for seen, value in ((ids, meta["id"]), (salts, row["cache_salt"])):
            check(value and value not in seen, source, "missing or repeated ID or cache salt")
            seen.add(value)
        check(meta["cached_tokens"] == 0 and meta["prompt_tokens"] == workload["prompt_tokens"],
              source, "unexpected prompt count or cache reuse")
        check(meta["completion_tokens"] == tokens and meta["finish_reason"]["type"] == "length",
              source, "incomplete response")
        chunks = row["chunks"]
        elapsed = row["done_ns"] - row["started_ns"]
        check(len(chunks) >= 2 and chunks[0][1] == 1 and chunks[1][1] == 2
              and chunks[-1][1] == tokens and 0 <= chunks[0][0] < chunks[-1][0] <= elapsed
              and all(a[0] <= b[0] and a[1] < b[1] for a, b in zip(chunks, chunks[1:])),
              source, "invalid stream timing or token counts")
        first = chunks[0][0]
        decode = (tokens - 1) * 1e9 / (chunks[-1][0] - first)
        check(math.isclose(decode, row["decode_tps"]) and math.isclose(first / 1e6, row["ttft_ms"]),
              source, "decode or first-token timing mismatch")
        queue = meta["queue_time"] * 1000
        check(math.isfinite(queue) and queue >= 0, source, "invalid queue time")
        samples.append({
            "decode": decode, "ttft": first / 1e6, "e2e": elapsed / 1e6,
            "queue": queue, "first_to_second": (chunks[1][0] - first) / 1e6,
        })

    runtime = max(r["done_ns"] for r in rows) - min(r["started_ns"] for r in rows)
    throughput = count * tokens * 1e9 / runtime
    rates = [s["decode"] for s in samples]
    metrics = {
        "aggregate_output_tps": throughput,
        "mean_decode_tps_per_stream": stats.mean(rates),
    }
    if "min_decode_tps_per_stream" in summary:  # RUN-0005 only exported the mean.
        metrics["min_decode_tps_per_stream"] = min(rates)
    for key, value in metrics.items():
        check(math.isclose(value, summary[key]), path, f"{key} differs from request records")
    return summary, samples, min(rates), throughput


def summarize(root, concurrency, admission, workload, ids, salts):
    records = [verify_trial(root, concurrency, t, workload, ids, salts) for t in (1, 2, 3)]
    summaries, batches, minima, throughputs = zip(*records)
    # RUN-0005 had no Prometheus endpoint. New runs require engine evidence.
    server = json.loads((root / "preflight-server.json").read_text())
    estimates = []
    if server.get("enable_metrics"):
        for summary in summaries:
            stem = summary["phase"]
            engine = json.loads((root / f"{stem}-engine.json").read_text())
            check(engine["verified_uncached_prompts"] == summary["requests_ok"],
                  root, f"{stem} cache accounting mismatch")
            estimates.append(engine["estimated_tflops_per_gpu"])
            for boundary in ("before", "after"):
                snapshot = root / f"{stem}-{boundary}-server.json"
                state = json.loads(snapshot.read_text())
                check(state["internal_states"][0]["effective_max_running_requests_per_dp"] == admission
                      and state["chunked_prefill_size"] == server["chunked_prefill_size"],
                      snapshot, "changed admission or prefill settings")
    samples = [sample for batch in batches for sample in batch]
    mean = stats.mean(throughputs)
    sd = stats.stdev(throughputs)
    radius = 4.302652729749 * sd / math.sqrt(3)  # Student t, two-sided 95%, df=2

    def gpu_mean(key, scale=1):
        n = sum(s["gpu_samples"] for s in summaries)
        if n and all(s[key] is not None for s in summaries):
            return sum(s[key] * s["gpu_samples"] for s in summaries) / n / scale
        return None

    energy = [s["energy_j"] for s in summaries]
    result = {
        "directory": str(root),
        "concurrency": concurrency,
        "admission": admission,
        "chunked_prefill_size": server.get("chunked_prefill_size"),
        "trial_estimated_tflops_per_gpu": estimates,
        "trials": len(records),
        "requests": len(samples),
        "output_tokens": len(samples) * workload["output_tokens"],
        "trial_min_decode_tps_per_user": minima,
        "trial_throughput_tps": throughputs,
        "min_decode_tps_per_user": min(minima),
        "mean_decode_tps_per_user": stats.mean(s["decode"] for s in samples),
        "mean_throughput_tps": mean,
        "sd_throughput_tps": sd,
        "ci95_throughput_tps": [mean - radius, mean + radius],
        "max_first_to_second_ms": max(s["first_to_second"] for s in samples),
        "mean_gpu_util_pct": gpu_mean("mean_gpu_util_pct"),
        "mean_temperature_c": gpu_mean("mean_temperature_c"),
        "mean_power_w": gpu_mean("mean_power_mw", 1000),
        "energy_j": sum(energy) if None not in energy else None,
    }
    for key in ("ttft", "e2e", "queue"):
        values = [s[key] for s in samples]
        result[f"p50_{key}_ms"] = stats.median(values)
        result[f"max_{key}_ms"] = max(values)
    return result


def analyze(root):
    server = json.loads((root / "preflight-server.json").read_text())
    state = (server.get("internal_states") or [{}])[0]
    admission = state.get("effective_max_running_requests_per_dp") or server["max_running_requests"]
    workload = json.loads((root / "workload.json").read_text())
    exit_state = json.loads((root / "exit-state.json").read_text())
    check(exit_state.get("exit_code") == 0, root, "missing successful exit")
    groups = defaultdict(set)
    for path in root.iterdir():
        match = re.fullmatch(r"c(\d+)-trial(\d+)-(?:requests\.jsonl|summary\.json)", path.name)
        if match:
            concurrency, trial = map(int, match.groups())
            groups[concurrency].add(trial)
    check(groups, root, "no measured trials")
    if (root / "plan.json").is_file():
        plan = json.loads((root / "plan.json").read_text())
        check(plan.get("admission", admission) == admission, root, "admission differs from plan")
        check(plan["request_budget"] == {str(c): max(64, 3 * c) for c in groups},
              root, "measured concurrency or request budget differs from plan")
    ids, salts = set(), set()
    for concurrency, trials in sorted(groups.items()):
        check(trials == {1, 2, 3}, root, f"c{concurrency} requires trials 1, 2 and 3")
        yield summarize(root, concurrency, admission, workload, ids, salts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", type=Path, nargs="+")
    args = parser.parse_args()
    results = [row for root in args.directories for row in analyze(root)]
    print(json.dumps(results, indent=2, allow_nan=False))
