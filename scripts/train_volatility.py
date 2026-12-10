"""Run the preregistered historical volatility experiment."""

import argparse
import json
import platform

from pathlib import Path

import numpy as np
import sklearn

from marketmind.data.journal import canonical_json

from marketmind.research.volatility import (
    run_experiment,
    verify_features,
)


def print_results(title, results):
    print(f"\n=== {title} ===")

    print(
        f"{'Model':24}"
        f"{'MAE (bp)':>12}"
        f"{'RMSE (bp)':>12}"
        f"{'QLIKE':>12}"
    )

    for name, result in results.items():
        score = result["aggregate"]

        print(
            f"{name:24}"
            f"{score['mae'] * 10000:12.3f}"
            f"{score['rmse'] * 10000:12.3f}"
            f"{score['qlike']:12.5f}"
        )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dataset",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    dataset = json.loads(args.dataset.read_text())

    verify_features(dataset)

    report, predictions = run_experiment(
        dataset["records"]
    )

    report["feature_dataset_sha256"] = (
        dataset["content_sha256"]
    )

    report["environment"] = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scikit_learn": sklearn.__version__,
        "architecture": platform.machine(),
    }

    print("=== CHRONOLOGICAL PARTITIONS ===")

    for name, count in report["counts"].items():
        print(f"{name:15} {count:,}")

    print(
        "Validation starts:",
        report["validation_start"],
    )

    print(
        "Test starts:",
        report["test_start"],
    )

    print_results(
        "VALIDATION RESULTS",
        report["validation"],
    )

    print_results(
        "HELD-OUT TEST RESULTS",
        report["test"],
    )

    selected = report["selected_model"]
    baseline = report["selected_financial_baseline"]

    print("\n=== FROZEN MODEL SELECTION ===")

    print("Selected on validation:", selected)
    print("Financial baseline:", baseline)

    improvement = (
        report["selected_model_test_mae_improvement_pct"]
    )

    if improvement is not None:
        print(
            "Selected model test MAE improvement: "
            f"{improvement:.2f}%"
        )

    print("\n=== SELECTED MODEL BY INSTRUMENT ===")

    for symbol, result in report["test"][
        selected
    ]["by_symbol"].items():
        print(
            f"{symbol:6} "
            f"MAE: {result['mae'] * 10000:8.3f} bp | "
            f"RMSE: {result['rmse'] * 10000:8.3f} bp | "
            f"Samples: {result['samples']}"
        )

    directory = Path("artifacts/research")
    directory.mkdir(parents=True, exist_ok=True)

    report_path = directory / "volatility-report.json"

    predictions_path = (
        directory / "volatility-predictions.json"
    )

    report_path.write_text(
        canonical_json(report) + "\n"
    )

    predictions_path.write_text(
        canonical_json(predictions) + "\n"
    )

    print("\nSaved report:", report_path)
    print("Saved predictions:", predictions_path)

    print("\nRetrospective research only.")
    print("No trading profitability claims.")
    print("No independent-sample significance claims.")


if __name__ == "__main__":
    main()
