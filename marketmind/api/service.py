"""Stateless native replay application service."""

from marketmind.api.schemas import ReplayRequest

from marketmind.ui.replay import (
    ReplaySession,
    load_cases,
    load_policies,
)


class UnknownResource(Exception):
    pass


class InvalidIntervention(Exception):
    pass


def replay(request: ReplayRequest):
    cases = load_cases()
    policies = load_policies()

    if request.scenario not in cases:
        raise UnknownResource("Unknown market scenario")

    if request.policy not in policies:
        raise UnknownResource("Unknown execution policy")

    tape = cases[request.scenario]

    # Every request owns its simulation and checkpoints.
    # Never share mutable native state between clients.
    session = ReplaySession(
        tape,
        policies[request.policy],
    )

    if request.step >= session.decision_count:
        raise InvalidIntervention(
            "Decision occurs after policy completion"
        )

    state = session.state_at(request.step)

    alternatives = session.alternatives(
        request.step
    )

    if request.action not in alternatives:
        raise InvalidIntervention(
            "Action unavailable at selected decision"
        )

    selected = alternatives[request.action]

    original = session.original_trace

    if (
        not selected["completed"]
        or original[-1]["remaining"] != 0
        or selected["trace"][-1]["remaining"] != 0
    ):
        raise RuntimeError(
            "Execution reconciliation failed"
        )

    return {
        "scenario": request.scenario,
        "policy": request.policy,
        "intervention_step": request.step,

        "original_action": (
            original[request.step]["action"]
        ),

        "intervention_action": request.action,

        "original_shortfall": session.original_cost,

        "counterfactual_shortfall": (
            selected["shortfall"]
        ),

        "savings": selected["savings"],

        "observation": {
            "remaining_steps": state[0],
            "remaining_shares": state[1],
            "half_spread": state[2],
            "direction": state[3],
        },

        "market": [
            {
                "step": index,
                "reference": tick.reference,
                "bid": (
                    tick.reference - tick.half_spread
                ),
                "ask": (
                    tick.reference + tick.half_spread
                ),
            }
            for index, tick in enumerate(tape)
        ],

        "original_trace": original,

        "counterfactual_trace": selected["trace"],

        "alternatives": [
            {
                "action": name,
                "shortfall": branch["shortfall"],
                "savings": branch["savings"],
            }
            for name, branch in alternatives.items()
        ],

        "original_replay_verified": True,
        "completed": True,

        "market_type": "synthetic",
        "cost_unit": "ticks_per_target_share",
        "hindsight": True,
    }
