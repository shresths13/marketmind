"""Evaluate uncertainty without changing the frozen model."""

import json
import math

from pathlib import Path

from marketmind.data.journal import canonical_json

from marketmind.research.robustness import (
    BLOCK_LENGTHS,
    paired_losses,
    bootstrap,
    instrument_results,
)


def main():
    directory = Path("artifacts/research")

    original = json.loads(
        (directory / "volatility-report.json").read_text()
    )

    predictions = json.loads(
        (directory / "volatility-predictions.json").read_text()
    )

    model = original["selected_model"]
    baseline = original["selected_financial_baseline"]

    assert model == "ridge"
    assert baseline == "historical_20d"

    assert len(predictions) == original["counts"]["test"]

    dates, symbols, candidate, reference = paired_losses(
        predictions, model, baseline
    )

    assert len(dates) == 143
    assert len(symbols) == 5
    assert dates[0] == original["test_start"]

    for name, errors in (
        (model, candidate),
        (baseline, reference),
    ):
        expected = original["test"][name]["aggregate"]["mae"]

        if not math.isclose(
            float(errors.mean()), expected,
            rel_tol=1e-10, abs_tol=1e-12,
        ):
            raise ValueError("Frozen forecast report mismatch")

    results = [
        bootstrap(candidate, reference, length)
        for length in BLOCK_LENGTHS
    ]

    instruments = instrument_results(
        symbols, candidate, reference
    )

    print("=== FROZEN FORECAST ROBUSTNESS ===")
    print("Model:", model)
    print("Baseline:", baseline)
    print("Trading dates:", len(dates))
    print("Instruments:", len(symbols))
    print("Forecast observations:", len(predictions))

    print("\n=== PAIRED BLOCK BOOTSTRAP ===")

    for row in results:
        low, high = row["improvement_interval_pct"]

        print(
            f"Block {row['block_length']:2} sessions | "
            f"Improvement: "
            f"{row['relative_improvement_pct']:.2f}% | "
            f"95% interval: [{low:.2f}%, {high:.2f}%]"
        )

        print(
            "  Positive resample fraction: "
            f"{row['positive_resample_fraction']:.2%}"
        )

    print("\n=== IMPROVEMENT BY INSTRUMENT ===")

    for symbol, result in instruments.items():
        print(
            f"{symbol:6} | "
            f"Baseline MAE: {result['baseline_mae_bp']:8.3f} bp | "
            f"Ridge MAE: {result['model_mae_bp']:8.3f} bp | "
            f"Improvement: {result['improvement_pct']:7.2f}%"
        )

    print("\n=== LEAVE-ONE-INSTRUMENT-OUT ===")

    exclusions = {}

    for i, symbol in enumerate(symbols):
        keep = [
            j for j in range(len(symbols)) if i != j
        ]

        model_error = candidate[:, keep].mean()
        baseline_error = reference[:, keep].mean()

        improvement = float(
            100 * (1 - model_error / baseline_error)
        )

        exclusions[symbol] = improvement

        print(
            f"Exclude {symbol:6}: "
            f"{improvement:.2f}% improvement"
        )

    report = {
        "model": model,
        "baseline": baseline,
        "feature_dataset_sha256": (
            original["feature_dataset_sha256"]
        ),
        "dates": len(dates),
        "observations": len(predictions),
        "primary_block_length": 10,
        "bootstrap": results,
        "instruments": instruments,
        "leave_one_instrument_out": exclusions,
        "analysis_type": "post_hoc_robustness",
    }

    path = directory / "volatility-robustness.json"

    path.write_text(
        canonical_json(report) + "\n"
    )

    print("\nSaved:", path)
    print("No model retraining or test-set tuning performed.")
    print("Intervals are approximate and dependence-aware.")
    print("Positive resample fractions are not p-values.")


if __name__ == "__main__":
    main()
