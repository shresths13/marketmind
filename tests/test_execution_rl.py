import unittest

from marketmind.rl.execution import (
    Action,
    ExecutionEnvironment,
    MarketTick,
    generate_tape,
)

from marketmind.rl.qlearning import (
    QPolicy,
    immediate,
    run_policy,
)


TAPE = (
    MarketTick(100, 2, 2),
    MarketTick(101, 2, 0),
    MarketTick(103, 2, 4),
)


class ExecutionTests(unittest.TestCase):
    def environment(self):
        return ExecutionEnvironment(
            TAPE, target=6, slice_size=3
        )

    def test_aggressive_execution(self):
        env = self.environment()

        state, reward, done, info = env.step(
            Action.AGGRESSIVE
        )

        self.assertEqual(info["filled"], 3)
        self.assertEqual(info["cost"], 306)
        self.assertEqual(env.remaining, 3)
        self.assertFalse(done)
        self.assertEqual(reward, -1)

    def test_passive_partial_fill(self):
        env = self.environment()

        _, reward, _, info = env.step(
            Action.PASSIVE
        )

        self.assertEqual(info["filled"], 2)
        self.assertEqual(info["cost"], 196)
        self.assertEqual(env.remaining, 4)

        self.assertAlmostEqual(reward, 4 / 6)

    def test_deadline_completion(self):
        env = self.environment()

        env.step(Action.WAIT)
        env.step(Action.WAIT)

        with self.assertRaises(ValueError):
            env.step(Action.WAIT)

        state, reward, done, info = env.step(
            Action.AGGRESSIVE
        )

        self.assertTrue(done)
        self.assertIsNone(state)
        self.assertEqual(info["filled"], 6)
        self.assertEqual(
            env.implementation_shortfall(), 5
        )

    def test_fork_independence(self):
        original = self.environment()

        original.step(Action.PASSIVE)

        branch = original.fork()

        branch.step(Action.AGGRESSIVE)
        original.step(Action.WAIT)

        self.assertEqual(branch.remaining, 1)
        self.assertEqual(original.remaining, 4)

        branch.step(Action.AGGRESSIVE)
        original.step(Action.AGGRESSIVE)

        self.assertTrue(branch.done)
        self.assertTrue(original.done)

        self.assertNotEqual(
            branch.implementation_shortfall(),
            original.implementation_shortfall(),
        )

    def test_identical_branch_replay(self):
        original = self.environment()

        original.step(Action.WAIT)

        branch = original.fork()

        for action in (
            Action.PASSIVE,
            Action.AGGRESSIVE,
        ):
            self.assertEqual(
                original.step(action),
                branch.step(action),
            )

    def test_hidden_future_liquidity(self):
        original = self.environment()

        alternative = ExecutionEnvironment((
            MarketTick(100, 2, 0),
            MarketTick(500, 10, 1),
            MarketTick(400, 20, 1),
        ), target=6, slice_size=3)

        self.assertEqual(
            original.observation(),
            alternative.observation(),
        )

    def test_seed_reproducibility(self):
        self.assertEqual(
            generate_tape(42),
            generate_tape(42),
        )

        self.assertEqual(
            run_policy(generate_tape(42), immediate),
            run_policy(generate_tape(42), immediate),
        )


class QLearningTests(unittest.TestCase):
    def test_terminal_update(self):
        agent = QPolicy(alpha=0.5)

        state = (1, 3, 2, 0)

        agent.update(
            state, Action.AGGRESSIVE, -4, None
        )

        self.assertEqual(
            agent.values[(state, Action.AGGRESSIVE)],
            -2,
        )

    def test_reproducible_training(self):
        first = QPolicy(seed=42)
        second = QPolicy(seed=42)

        first.train(range(20))
        second.train(range(20))

        self.assertEqual(
            first.export(), second.export()
        )

        self.assertGreater(len(first.values), 0)

    def test_evaluation_does_not_train(self):
        agent = QPolicy()

        agent.train(range(20))

        before = agent.export()

        result = run_policy(
            generate_tape(1000),
            agent.choose,
        )

        self.assertEqual(result["filled"], 12)
        self.assertEqual(agent.export(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
