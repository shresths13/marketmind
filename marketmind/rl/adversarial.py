"""Budget-matched evolutionary stress testing of frozen policies."""

import math
import random

from dataclasses import asdict
from statistics import mean

from .execution import MarketTick
from .qlearning import passive_first, run_policy
from .counterfactual import audit_episode


HORIZON = 8
SPREADS = (1, 2, 4)
MAX_MOVE = 7
MAX_FLOW = 4
ELITE_SIZE = 20


def validate_tape(tape):
    if len(tape) != HORIZON:
        raise ValueError("Unexpected scenario horizon")

    if tape[0].reference != 10000:
        raise ValueError("Unexpected initial price")

    for i, tick in enumerate(tape):
        if tick.half_spread not in SPREADS:
            raise ValueError("Invalid spread")

        if not 0 <= tick.passive_flow <= MAX_FLOW:
            raise ValueError("Invalid liquidity")

        if i and abs(
            tick.reference - tape[i - 1].reference
        ) > MAX_MOVE:
            raise ValueError("Price movement exceeds bound")

    return True


def random_tape(rng):
    price = 10000
    ticks = []

    for i in range(HORIZON):
        if i:
            price += rng.randint(-MAX_MOVE, MAX_MOVE)

        ticks.append(MarketTick(
            price,
            rng.choice(SPREADS),
            rng.randint(0, MAX_FLOW),
        ))

    return tuple(ticks)


def mutate(tape, rng):
    validate_tape(tape)

    moves = [
        tape[i].reference - tape[i - 1].reference
        for i in range(1, HORIZON)
    ]

    spreads = [tick.half_spread for tick in tape]
    flows = [tick.passive_flow for tick in tape]

    for _ in range(rng.randint(1, 3)):
        field = rng.randrange(3)

        if field == 0:
            i = rng.randrange(len(moves))

            moves[i] = rng.randint(
                -MAX_MOVE, MAX_MOVE
            )

        elif field == 1:
            i = rng.randrange(HORIZON)
            spreads[i] = rng.choice(SPREADS)

        else:
            i = rng.randrange(HORIZON)
            flows[i] = rng.randint(0, MAX_FLOW)

    price = 10000
    result = []

    for i in range(HORIZON):
        if i:
            price += moves[i - 1]

        result.append(MarketTick(
            price, spreads[i], flows[i]
        ))

    result = tuple(result)

    validate_tape(result)

    return result


def policy_gap(tape, policy):
    validate_tape(tape)

    learned = run_policy(tape, policy)
    baseline = run_policy(tape, passive_first)

    return (
        learned["shortfall"]
        - baseline["shortfall"]
    )


def search(score, seed, budget=500,
           evolutionary=False, elite_size=ELITE_SIZE):

    if not 1 <= elite_size <= budget:
        raise ValueError("Invalid elite size")

    rng = random.Random(seed)

    seen = set()
    evaluated = []
    population = []

    best_tape = None
    best_score = -math.inf

    history = []
    attempts = 0

    while len(evaluated) < budget:
        attempts += 1

        if attempts > budget * 100:
            raise RuntimeError("Search exhausted diversity")

        if evolutionary and len(population) >= elite_size:

            # Maintain exploration as well as exploitation.
            if rng.random() < 0.15:
                tape = random_tape(rng)

            else:
                parent = rng.choice(population)[1]
                tape = mutate(parent, rng)

        else:
            tape = random_tape(rng)

        if tape in seen:
            continue

        seen.add(tape)

        value = float(score(tape))

        if not math.isfinite(value):
            raise ValueError("Nonfinite scenario score")

        evaluated.append(value)

        population.append((value, tape))

        population.sort(
            key=lambda item: item[0],
            reverse=True,
        )

        population = population[:elite_size]

        if value > best_score:
            best_score = value
            best_tape = tape

        count = len(evaluated)

        if count == 1 or count % 25 == 0 or count == budget:
            history.append({
                "evaluations": count,
                "best_score": best_score,
            })

    return {
        "evaluations": len(evaluated),
        "unique_scenarios": len(seen),
        "duplicate_proposals": attempts - len(seen),
        "best_score": best_score,
        "mean_discovered_score": mean(evaluated),
        "best_tape": [
            asdict(tick) for tick in best_tape
        ],
        "search_history": history,
    }


def stress_experiment(policy, seeds, budget=500):
    seeds = tuple(seeds)

    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("Invalid search seeds")

    def score(tape):
        return policy_gap(tape, policy)

    runs = []

    for seed in seeds:
        random_result = search(
            score, seed, budget,
            evolutionary=False,
        )

        evolutionary_result = search(
            score, seed, budget,
            evolutionary=True,
        )

        runs.append({
            "seed": seed,
            "random": random_result,
            "evolutionary": evolutionary_result,
            "best_failure_improvement": (
                evolutionary_result["best_score"]
                - random_result["best_score"]
            ),
        })

    differences = [
        run["best_failure_improvement"]
        for run in runs
    ]

    strongest_run = max(
        runs,
        key=lambda row: max(
            row["random"]["best_score"],
            row["evolutionary"]["best_score"],
        ),
    )

    strongest_algorithm = max(
        ("random", "evolutionary"),
        key=lambda name: strongest_run[name]["best_score"],
    )

    strongest = strongest_run[strongest_algorithm]

    tape = tuple(
        MarketTick(**tick)
        for tick in strongest["best_tape"]
    )

    audited = audit_episode(tape, policy)

    if not math.isclose(
        audited["excess_cost_vs_passive_ticks"],
        strongest["best_score"],
        rel_tol=0,
        abs_tol=1e-9,
    ):
        raise RuntimeError("Discovered failure did not replay")

    return {
        "market_type": "synthetic_stress",
        "budget_per_search": budget,
        "total_scenario_evaluations": (
            2 * budget * len(seeds)
        ),
        "runs": runs,
        "evolutionary_wins": sum(
            value > 1e-9 for value in differences
        ),
        "mean_best_failure_improvement": mean(differences),
        "worst_discovered_algorithm": strongest_algorithm,
        "worst_discovered_seed": strongest_run["seed"],
        "worst_discovered_episode": audited,
    }
