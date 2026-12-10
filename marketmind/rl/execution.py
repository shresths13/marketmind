"""Checkpointable optimal-execution research environment."""

import random

from dataclasses import dataclass
from enum import IntEnum

from marketmind import (
    Simulation,
    Order,
    Side,
    OrderType,
    EventOutcome,
)


class Action(IntEnum):
    WAIT = 0
    PASSIVE = 1
    AGGRESSIVE = 2


@dataclass(frozen=True)
class MarketTick:
    reference: int
    half_spread: int
    passive_flow: int


def generate_tape(seed, horizon=8):
    if not 2 <= horizon <= 100:
        raise ValueError("Invalid horizon")

    rng = random.Random(seed)

    price = 10000
    drift = rng.choice((-2, 0, 2))
    ticks = []

    for i in range(horizon):
        if i:
            price += drift + rng.randint(-5, 5)

        ticks.append(MarketTick(
            reference=price,
            half_spread=rng.choice((1, 2, 4)),
            passive_flow=rng.randint(0, 4),
        ))

    return tuple(ticks)


def available_actions(state):
    steps, remaining, spread, direction = state

    if steps == 1:
        return (Action.AGGRESSIVE,)

    return tuple(Action)


class ExecutionEnvironment:
    """Sequential, synthetic, fixed-quantity buy execution."""

    BUYER = 1
    QUOTER = 2
    FLOW = 3

    INITIAL_CASH = 1_000_000_000

    def __init__(self, tape, target=12, slice_size=3):
        self._tape = tuple(tape)

        if not 2 <= len(self._tape) <= 100:
            raise ValueError("Invalid scenario horizon")

        if not 1 <= target <= 100:
            raise ValueError("Invalid target quantity")

        if not 1 <= slice_size <= target:
            raise ValueError("Invalid slice size")

        for tick in self._tape:
            if (
                not 1 <= tick.half_spread <= 1000
                or not tick.half_spread < tick.reference <= 100000
                or not 0 <= tick.passive_flow <= 100
            ):
                raise ValueError("Invalid market tick")

        self.target = target
        self.slice_size = slice_size
        self.index = 0
        self.remaining = target
        self.timestamp = 0

        self.arrival_price = self._tape[0].reference
        self.total_cost = 0

        self._sim = Simulation()

        self._sim.register_agent(
            self.BUYER, self.INITIAL_CASH, 0
        )

        self._sim.register_agent(
            self.QUOTER, 0, 100000
        )

        self._sim.register_agent(
            self.FLOW, 0, 100000
        )

    @property
    def done(self):
        return self.remaining == 0

    def observation(self):
        if self.done:
            return None

        tick = self._tape[self.index]

        direction = 0

        if self.index:
            change = (
                tick.reference
                - self._tape[self.index - 1].reference
            )

            direction = (change > 0) - (change < 0)

        return (
            len(self._tape) - self.index,
            self.remaining,
            tick.half_spread,
            direction,
        )

    def _submit(self, owner, order_id, side, price, quantity):
        self.timestamp += 1

        self._sim.schedule_submit(
            self.timestamp,
            0,
            owner,
            Order(
                order_id,
                side,
                OrderType.Limit,
                price,
                quantity,
            ),
        )

        result = self._sim.step()

        if (
            result is None
            or result.outcome != EventOutcome.Submitted
        ):
            raise RuntimeError("Native submission failed")

        return result.trades

    def _cancel_if_active(self, owner, order_id):
        if not self._sim.is_active(order_id):
            return

        self.timestamp += 1

        self._sim.schedule_cancel(
            self.timestamp, 0, owner, order_id
        )

        result = self._sim.step()

        if (
            result is None
            or result.outcome != EventOutcome.Cancelled
        ):
            raise RuntimeError("Native cancellation failed")

    def step(self, action):
        if self.done:
            raise RuntimeError("Episode already completed")

        action = Action(action)

        state = self.observation()

        if action not in available_actions(state):
            raise ValueError("Action unavailable at deadline")

        tick = self._tape[self.index]

        terminal = self.index == len(self._tape) - 1

        ask = tick.reference + tick.half_spread
        bid = tick.reference - tick.half_spread

        base = self.index * 10 + 1

        quote_id = base
        buyer_id = base + 1
        flow_id = base + 2

        quantity = (
            self.remaining
            if terminal
            else min(self.remaining, self.slice_size)
        )

        self._submit(
            self.QUOTER,
            quote_id,
            Side.Sell,
            ask,
            self.target,
        )

        trades = []

        if action == Action.AGGRESSIVE:
            trades.extend(self._submit(
                self.BUYER,
                buyer_id,
                Side.Buy,
                ask,
                quantity,
            ))

        elif action == Action.PASSIVE:
            trades.extend(self._submit(
                self.BUYER,
                buyer_id,
                Side.Buy,
                bid,
                quantity,
            ))

        if tick.passive_flow:
            trades.extend(self._submit(
                self.FLOW,
                flow_id,
                Side.Sell,
                bid,
                tick.passive_flow,
            ))

        buyer_trades = [
            trade for trade in trades
            if trade.buy_order_id == buyer_id
        ]

        filled = sum(
            trade.quantity for trade in buyer_trades
        )

        cost = sum(
            trade.price * trade.quantity
            for trade in buyer_trades
        )

        self._cancel_if_active(self.BUYER, buyer_id)
        self._cancel_if_active(self.QUOTER, quote_id)
        self._cancel_if_active(self.FLOW, flow_id)

        self.remaining -= filled
        self.total_cost += cost
        self.index += 1

        account = self._sim.account(self.BUYER)

        if account.inventory != self.target - self.remaining:
            raise RuntimeError("Inventory mismatch")

        if account.cash != self.INITIAL_CASH - self.total_cost:
            raise RuntimeError("Cash mismatch")

        if not self._sim.ledger_reconciles():
            raise RuntimeError("Conservation failure")

        if terminal and not self.done:
            raise RuntimeError("Execution deadline violated")

        slippage = cost - self.arrival_price * filled

        reward = -slippage / self.target

        info = {
            "action": action.name,
            "filled": filled,
            "cost": cost,
            "remaining": self.remaining,
            "forced_completion": terminal,
        }

        return self.observation(), reward, self.done, info

    def implementation_shortfall(self):
        if not self.done:
            raise RuntimeError("Execution incomplete")

        return (
            self.total_cost
            - self.target * self.arrival_price
        ) / self.target

    def fork(self):
        """Create an independent counterfactual environment."""

        branch = object.__new__(ExecutionEnvironment)

        branch._tape = self._tape
        branch.target = self.target
        branch.slice_size = self.slice_size
        branch.index = self.index
        branch.remaining = self.remaining
        branch.timestamp = self.timestamp
        branch.arrival_price = self.arrival_price
        branch.total_cost = self.total_cost

        branch._sim = Simulation.from_checkpoint(
            self._sim.checkpoint()
        )

        return branch
