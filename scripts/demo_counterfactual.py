"""Run two market trajectories from an identical checkpoint."""

from marketmind import Order, OrderType, Side, Simulation


def main():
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

    simulation.step()

    checkpoint = simulation.checkpoint()

    baseline = Simulation.from_checkpoint(checkpoint)
    alternative = Simulation.from_checkpoint(checkpoint)

    alternative.schedule_cancel(15, 0, 2, 1)

    for name, branch in (
        ("Baseline", baseline),
        ("Liquidity withdrawal", alternative),
    ):
        trades = 0

        while (result := branch.step()) is not None:
            trades += len(result.trades)

        balance = branch.account(1)
        available = branch.available(1)

        print(f"\n{name}")
        print(f"  Executions:     {trades}")
        print(f"  Buyer cash:     {balance.cash}")
        print(f"  Inventory:      {balance.inventory}")
        print(f"  Available cash: {available.cash}")
        print(f"  Reconciled:     {branch.ledger_reconciles()}")


if __name__ == "__main__":
    main()
