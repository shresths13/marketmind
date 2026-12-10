import argparse
import csv
import io
import math
import subprocess
from collections import defaultdict
from pathlib import Path
from statistics import median

WORKLOADS = (
    "fresh",
    "moderate_history",
    "large_history",
    "deep_book",
)

METRICS = {
    "event_step": 256,
    "checkpoint_capture": 30,
    "checkpoint_restore": 30,
}

NUMERIC = (
    "mean_us",
    "p50_us",
    "p95_us",
    "p99_us",
    "timed_ops_per_sec",
)


def execute(binary):
    result = subprocess.run(
        [str(Path(binary).resolve())],
        capture_output=True,
        text=True,
        check=True,
    )

    rows = list(csv.DictReader(io.StringIO(result.stdout)))

    expected = {
        (workload, metric, trial)
        for workload in WORKLOADS
        for metric in METRICS
        for trial in range(1, 4)
    }

    actual = {
        (r["workload"], r["metric"], int(r["trial"]))
        for r in rows
    }

    if len(rows) != 36 or actual != expected:
        raise ValueError("Unexpected benchmark coverage")

    for row in rows:
        if int(row["samples"]) != METRICS[row["metric"]]:
            raise ValueError("Unexpected sample count")

        for field in NUMERIC:
            value = float(row[field])

            if not math.isfinite(value) or value < 0:
                raise ValueError("Invalid measurement")

        if float(row["timed_ops_per_sec"]) <= 0:
            raise ValueError("Invalid operation rate")

        if not (
            float(row["p50_us"])
            <= float(row["p95_us"])
            <= float(row["p99_us"])
        ):
            raise ValueError("Invalid percentile ordering")

    return rows


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--pairs", type=int, default=6)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", required=True)

    args = parser.parse_args()

    if args.pairs < 2 or args.pairs % 2:
        parser.error("Use an even number of pairs")

    binaries = {
        "baseline": args.baseline,
        "optimized": args.candidate,
    }

    print("Warming up both implementations...", flush=True)

    for binary in binaries.values():
        execute(binary)

    measurements = []
    grouped = defaultdict(list)

    for pair in range(1, args.pairs + 1):
        order = (
            ("baseline", "optimized")
            if pair % 2
            else ("optimized", "baseline")
        )

        print(
            f"Pair {pair}/{args.pairs}: {' then '.join(order)}",
            flush=True,
        )

        for position, version in enumerate(order, start=1):
            for row in execute(binaries[version]):
                measurements.append({
                    "pair": pair,
                    "position": position,
                    "version": version,
                    **row,
                })

                grouped[
                    (
                        pair,
                        version,
                        row["workload"],
                        row["metric"],
                    )
                ].append(row)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(measurements[0]),
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(measurements)

    def metric(pair, version, workload, kind, field):
        rows = grouped[(pair, version, workload, kind)]

        return median(float(r[field]) for r in rows)

    lines = [
        "# Alternating-Order Performance Validation",
        "",
        f"Paired benchmark runs: {args.pairs}.",
        "Each invocation includes three trials per workload.",
        "One warm-up invocation per implementation is excluded.",
        "",
        "| Workload | Before events/s | After events/s | "
        "Median paired speedup | Observed speedup range |",
        "|---|---:|---:|---:|---:|",
    ]

    print("\n=== PAIRED PERFORMANCE RESULTS ===")

    for workload in WORKLOADS:
        old = []
        new = []
        speedups = []
        reductions = []

        for pair in range(1, args.pairs + 1):
            before = metric(
                pair, "baseline", workload,
                "event_step", "timed_ops_per_sec",
            )

            after = metric(
                pair, "optimized", workload,
                "event_step", "timed_ops_per_sec",
            )

            old.append(before)
            new.append(after)
            speedups.append(after / before)

            before_p99 = metric(
                pair, "baseline", workload,
                "event_step", "p99_us",
            )

            after_p99 = metric(
                pair, "optimized", workload,
                "event_step", "p99_us",
            )

            if before_p99 > 0:
                reductions.append(
                    100 * (1 - after_p99 / before_p99)
                )

        print(
            f"{workload:20} "
            f"{median(old):12,.0f} -> "
            f"{median(new):12,.0f} events/s | "
            f"{median(speedups):8.2f}x"
        )

        print(
            f"  Speedup range: {min(speedups):.2f}x"
            f" to {max(speedups):.2f}x"
        )

        if reductions:
            print(
                f"  Median paired p99 reduction: "
                f"{median(reductions):.2f}%"
            )

        lines.append(
            f"| {workload} | {median(old):,.0f} | "
            f"{median(new):,.0f} | "
            f"{median(speedups):.2f}x | "
            f"{min(speedups):.2f}–{max(speedups):.2f}x |"
        )

    lines.extend([
        "",
        "## Methodology and limitations",
        "",
        "Both revisions use the unchanged benchmark source.",
        "Execution order alternates between paired runs.",
        "Statistics within each invocation are trial medians.",
        "Speedups are ratios calculated within each pair.",
        "Reported ranges are observed ranges, not confidence intervals.",
        "",
        "Measurements are synthetic timed event-step rates,",
        "not end-to-end exchange throughput.",
        "System load and thermal conditions remain uncontrolled.",
        "Independent hardware replication remains future work.",
        "",
        "The CSV retains per-trial summaries, not individual",
        "event-level latency samples.",
    ])

    Path(args.report).write_text("\n".join(lines) + "\n")

    print(f"\nSaved {len(measurements)} trial-summary rows.")


if __name__ == "__main__":
    main()
