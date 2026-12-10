"""Dependence-aware comparison of frozen volatility forecasts."""

import math

from collections import defaultdict
from datetime import date

import numpy as np


SEED = 42
BLOCK_LENGTHS = (5, 10, 20)
REPETITIONS = 10000


def paired_losses(predictions, model, baseline):
    """Construct aligned absolute-error matrices."""

    grouped = defaultdict(dict)
    symbols = set()

    for row in predictions:
        day = row["feature_date"]
        symbol = row["symbol"]

        if date.fromisoformat(day) >= date.fromisoformat(
            row["label_end"]
        ):
            raise ValueError("Invalid forecast chronology")

        if symbol in grouped[day]:
            raise ValueError("Duplicate prediction")

        actual = float(row["actual"])
        candidate = float(row["forecasts"][model])
        reference = float(row["forecasts"][baseline])

        if any(
            not math.isfinite(value) or value < 0
            for value in (actual, candidate, reference)
        ):
            raise ValueError("Invalid forecast")

        grouped[day][symbol] = (
            abs(actual - candidate),
            abs(actual - reference),
        )

        symbols.add(symbol)

    dates = sorted(grouped)
    symbols = sorted(symbols)

    if not dates or not symbols:
        raise ValueError("Empty prediction panel")

    for day in dates:
        if set(grouped[day]) != set(symbols):
            raise ValueError("Incomplete prediction panel")

    candidate = np.array([
        [grouped[day][symbol][0] for symbol in symbols]
        for day in dates
    ], dtype=np.float64)

    reference = np.array([
        [grouped[day][symbol][1] for symbol in symbols]
        for day in dates
    ], dtype=np.float64)

    return dates, symbols, candidate, reference


def circular_indices(n, block_length, rng):
    if not 1 <= block_length <= n:
        raise ValueError("Invalid block length")

    blocks = math.ceil(n / block_length)

    starts = rng.integers(
        0, n, size=blocks
    )

    indices = (
        starts[:, None]
        + np.arange(block_length)
    ) % n

    return indices.ravel()[:n]


def bootstrap(candidate, reference, block_length,
              repetitions=REPETITIONS, seed=SEED):

    candidate = np.asarray(candidate, dtype=np.float64)
    reference = np.asarray(reference, dtype=np.float64)

    if (
        candidate.shape != reference.shape
        or candidate.ndim != 2
        or candidate.size == 0
    ):
        raise ValueError("Invalid paired error matrices")

    if (
        not np.isfinite(candidate).all()
        or not np.isfinite(reference).all()
        or np.any(candidate < 0)
        or np.any(reference < 0)
    ):
        raise ValueError("Invalid absolute errors")

    if not 1 <= block_length <= len(candidate):
        raise ValueError("Invalid block length")

    if repetitions < 100:
        raise ValueError("Insufficient bootstrap repetitions")

    rng = np.random.default_rng(seed)

    candidate_daily = candidate.mean(axis=1)
    reference_daily = reference.mean(axis=1)

    if reference_daily.mean() <= 0:
        raise ValueError("Zero baseline error")

    differences = np.empty(repetitions)
    improvements = np.empty(repetitions)

    for i in range(repetitions):
        indices = circular_indices(
            len(candidate_daily),
            block_length,
            rng,
        )

        model_mae = candidate_daily[indices].mean()
        baseline_mae = reference_daily[indices].mean()

        differences[i] = (
            baseline_mae - model_mae
        ) * 10000

        if baseline_mae <= 0:
            improvements[i] = np.nan
        else:
            improvements[i] = (
                100 * (1 - model_mae / baseline_mae)
            )

    finite = improvements[np.isfinite(improvements)]

    if len(finite) != repetitions:
        raise ValueError("Undefined relative improvement")

    def interval(values):
        return [
            float(value)
            for value in np.quantile(
                values, [0.025, 0.975]
            )
        ]

    return {
        "block_length": block_length,
        "repetitions": repetitions,
        "seed": seed,
        "mae_improvement_bp": float(
            (reference.mean() - candidate.mean())
            * 10000
        ),
        "relative_improvement_pct": float(
            100 * (
                1 - candidate.mean() / reference.mean()
            )
        ),
        "difference_interval_bp": interval(differences),
        "improvement_interval_pct": interval(improvements),
        "positive_resample_fraction": float(
            np.mean(differences > 0)
        ),
    }


def instrument_results(symbols, candidate, reference):
    result = {}

    for i, symbol in enumerate(symbols):
        model_mae = float(candidate[:, i].mean())
        baseline_mae = float(reference[:, i].mean())

        result[symbol] = {
            "model_mae_bp": model_mae * 10000,
            "baseline_mae_bp": baseline_mae * 10000,
            "improvement_pct": (
                100 * (1 - model_mae / baseline_mae)
                if baseline_mae > 0 else None
            ),
        }

    return result
