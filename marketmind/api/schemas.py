"""Versioned public API contracts."""

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


ActionName = Literal[
    "WAIT",
    "PASSIVE",
    "AGGRESSIVE",
]


class ReplayRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    scenario: str = Field(
        min_length=1,
        max_length=120,
    )

    policy: str = Field(
        min_length=1,
        max_length=120,
    )

    step: int = Field(ge=0, le=7)

    action: ActionName


class MarketObservation(BaseModel):
    remaining_steps: int
    remaining_shares: int
    half_spread: int
    direction: int


class MarketPoint(BaseModel):
    step: int
    reference: int
    bid: int
    ask: int


class ExecutionStep(BaseModel):
    step: int
    action: ActionName
    filled: int
    remaining: int
    spread: int
    direction: int
    cumulative_cost: float
    reward: float


class AlternativeOutcome(BaseModel):
    action: ActionName
    shortfall: float
    savings: float


class ReplayResponse(BaseModel):
    scenario: str
    policy: str
    intervention_step: int

    original_action: ActionName
    intervention_action: ActionName

    original_shortfall: float
    counterfactual_shortfall: float
    savings: float

    observation: MarketObservation
    market: list[MarketPoint]

    original_trace: list[ExecutionStep]
    counterfactual_trace: list[ExecutionStep]

    alternatives: list[AlternativeOutcome]

    original_replay_verified: bool
    completed: bool

    market_type: Literal["synthetic"]
    cost_unit: Literal["ticks_per_target_share"]
    hindsight: bool
