import gc
import unittest

from marketmind import (
    CancelOrder,
    EventOutcome,
    Order,
    OrderType,
    Side,
    Simulation,
    SubmitOrder,
)


def setup_market():
    simulation = Simulation()
    simulation.register_agent(1, 10000, 0)
    simulation.register_agent(2, 0, 20)

    simulation.schedule_submit(
        10, 0, 2,
        Order(1, Side.Sell, OrderType.Limit, 90, 10),
    )

    simulation.schedule_submit(
        20, 0, 1,
        Order(2, Side.Buy, OrderType.Limit, 100, 6),
    )

    simulation.schedule_cancel(30, 0, 2, 1)

    return simulation


def drain(simulation):
    trace = []

    while True:
        result = simulation.step()

        if result is None:
            break

        key = result.event.key

        trace.append((
            key.timestamp,
            key.priority,
            key.sequence,
            result.outcome,
            tuple(
                (
                    trade.buy_order_id,
                    trade.sell_order_id,
                    trade.price,
                    trade.quantity,
                )
                for trade in result.trades
            ),
        ))

    return trace


class NativeInterfaceTests(unittest.TestCase):
    def test_event_lifecycle(self):
        simulation = setup_market()

        self.assertEqual(simulation.pending, 3)

        sell = simulation.step()

        self.assertIsInstance(
            sell.event.payload, SubmitOrder
        )

        self.assertEqual(sell.event.payload.agent_id, 2)
        self.assertEqual(sell.trades, [])

        buy = simulation.step()

        self.assertEqual(
            buy.outcome, EventOutcome.Submitted
        )

        self.assertEqual(len(buy.trades), 1)
        self.assertEqual(buy.trades[0].price, 90)
        self.assertEqual(buy.trades[0].quantity, 6)

        cancellation = simulation.step()

        self.assertIsInstance(
            cancellation.event.payload, CancelOrder
        )

        self.assertEqual(
            cancellation.outcome, EventOutcome.Cancelled
        )

        self.assertEqual(simulation.account(1).cash, 9460)
        self.assertEqual(simulation.account(1).inventory, 6)
        self.assertEqual(simulation.account(2).inventory, 14)
        self.assertTrue(simulation.ledger_reconciles())
        self.assertEqual(simulation.now, 30)
        self.assertIsNone(simulation.step())

    def test_counterfactual_branches(self):
        original = setup_market()
        original.step()

        checkpoint = original.checkpoint()

        baseline = Simulation.from_checkpoint(checkpoint)
        alternative = Simulation.from_checkpoint(checkpoint)

        alternative.schedule_cancel(15, 0, 2, 1)

        baseline_trace = drain(baseline)
        alternative_trace = drain(alternative)

        self.assertNotEqual(
            baseline_trace, alternative_trace
        )

        self.assertEqual(baseline.account(1).inventory, 6)
        self.assertEqual(alternative.account(1).inventory, 0)

        self.assertEqual(alternative.account(1).cash, 10000)
        self.assertEqual(alternative.available(1).cash, 9400)

        self.assertEqual(original.now, 10)
        self.assertEqual(original.pending, 2)
        self.assertTrue(original.is_active(1))

        self.assertEqual(drain(original), baseline_trace)

    def test_repeated_restoration(self):
        simulation = setup_market()
        simulation.step()

        checkpoint = simulation.checkpoint()

        reference = drain(simulation)

        for _ in range(100):
            branch = Simulation.from_checkpoint(checkpoint)
            self.assertEqual(drain(branch), reference)

    def test_checkpoint_lifetime(self):
        simulation = setup_market()
        simulation.step()

        checkpoint = simulation.checkpoint()

        del simulation
        gc.collect()

        branch = Simulation.from_checkpoint(checkpoint)

        self.assertEqual(len(branch.step().trades), 1)
        self.assertTrue(branch.ledger_reconciles())

    def test_native_validation(self):
        simulation = Simulation()
        simulation.register_agent(1, 100, 0)

        simulation.schedule_submit(
            1, 0, 1,
            Order(1, Side.Buy, OrderType.Limit, 100, 2),
        )

        result = simulation.step()

        self.assertEqual(
            result.outcome, EventOutcome.InvalidOrder
        )

        self.assertEqual(simulation.account(1).cash, 100)
        self.assertEqual(
            simulation.exchange_snapshot().seen_ids, []
        )

        with self.assertRaises((TypeError, OverflowError)):
            simulation.schedule_cancel(-1, 0, 1, 1)

        with self.assertRaises(ValueError):
            simulation.schedule_cancel(0, 0, 1, 1)

        with self.assertRaises(RuntimeError):
            simulation.register_agent(2, 100, 0)

    def test_snapshot_isolation(self):
        simulation = setup_market()
        simulation.step()

        snapshot = simulation.exchange_snapshot()

        self.assertEqual(len(snapshot.resting_orders), 1)
        self.assertEqual(snapshot.seen_ids, [1])

        ids = snapshot.seen_ids
        ids.clear()

        self.assertEqual(
            simulation.exchange_snapshot().seen_ids, [1]
        )

        with self.assertRaises(AttributeError):
            simulation.account(1).cash = 0

        self.assertEqual(simulation.account(1).cash, 10000)

    def test_sequence_preservation(self):
        simulation = setup_market()
        simulation.step()

        branch = Simulation.from_checkpoint(
            simulation.checkpoint()
        )

        first = simulation.schedule_cancel(25, 0, 2, 1)
        second = branch.schedule_cancel(25, 0, 2, 1)

        self.assertEqual(first.sequence, 3)
        self.assertEqual(first.sequence, second.sequence)
        self.assertEqual(drain(simulation), drain(branch))


if __name__ == "__main__":
    unittest.main(verbosity=2)
