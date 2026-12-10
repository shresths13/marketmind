import unittest

from pathlib import Path

from streamlit.testing.v1 import AppTest


APP = (
    Path(__file__).resolve().parents[1]
    / "marketmind" / "ui" / "app.py"
)


class TimeMachineUITests(unittest.TestCase):

    def test_initial_render(self):
        app = AppTest.from_file(
            str(APP), default_timeout=30
        ).run()

        self.assertEqual(len(app.exception), 0)
        self.assertGreaterEqual(len(app.metric), 7)

    def test_original_action_intervention(self):
        app = AppTest.from_file(
            str(APP), default_timeout=30
        ).run()

        app.selectbox(
            key="intervention"
        ).select("PASSIVE").run()

        self.assertEqual(len(app.exception), 0)

        metric = next(
            m for m in app.metric
            if m.label == "Realized savings"
        )

        self.assertAlmostEqual(
            float(metric.value), 0
        )

    def test_rewind_to_deadline(self):
        app = AppTest.from_file(
            str(APP), default_timeout=30
        ).run()

        app.selectbox(
            key="rewind"
        ).select(7).run()

        self.assertEqual(len(app.exception), 0)

        self.assertEqual(
            app.selectbox(
                key="intervention"
            ).value,
            "AGGRESSIVE",
        )

    def test_change_execution_policy(self):
        app = AppTest.from_file(
            str(APP), default_timeout=30
        ).run()

        app.selectbox(
            key="policy"
        ).select("Neural fitted Q").run()

        self.assertEqual(len(app.exception), 0)

    def test_change_market_scenario(self):
        app = AppTest.from_file(
            str(APP), default_timeout=30
        ).run()

        app.selectbox(
            key="scenario"
        ).select(
            "Random-scenario audit failure"
        ).run()

        self.assertEqual(len(app.exception), 0)


if __name__ == "__main__":
    unittest.main()
