import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from marketmind.paper_execution import PaperExecution


class TestPaperDashboard(unittest.TestCase):

    def setUp(self):
        env = patch.dict(os.environ, {
            "MARKETMIND_PAPER_KEY": "test-key",
            "MARKETMIND_PAPER_SECRET": "test-secret",
            "MARKETMIND_ENABLE_PAPER_ORDERS": "0",
        })
        env.start()
        self.addCleanup(env.stop)

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.broker = PaperExecution(
            Path(temp.name) / "test.sqlite3"
        )

        transport = patch.object(
            self.broker._opener,
            "open",
            side_effect=AssertionError(
                "Unexpected network request"
            ),
        )
        transport.start()
        self.addCleanup(transport.stop)

        factory = patch(
            "marketmind.paper_controls.PaperExecution",
            return_value=self.broker,
        )
        factory.start()
        self.addCleanup(factory.stop)

        submit = patch.object(
            self.broker,
            "submit_buy",
            return_value={"status": "accepted"},
        )
        self.submit = submit.start()
        self.addCleanup(submit.stop)

    def launch(self):
        app = AppTest.from_string(
            "from marketmind.paper_controls import "
            "render_order_controls\n"
            "render_order_controls([])"
        ).run()

        self.assertFalse(app.exception)
        return app

    @staticmethod
    def button(app, label):
        return next(
            button for button in app.button
            if button.label == label
        )

    def preview(self, app, symbol="AAPL", price="1.00"):
        app.text_input[0].set_value(symbol)
        app.text_input[1].set_value(price)

        self.button(app, "Preview order").click().run()
        self.assertFalse(app.exception)

    def test_read_only_confirmation_disabled(self):
        app = self.launch()
        self.preview(app)

        self.assertTrue(
            self.button(app, "Confirm paper order").disabled
        )
        self.submit.assert_not_called()

    def test_preview_does_not_submit(self):
        app = self.launch()
        self.preview(app)

        payload = app.session_state["mm_paper_preview"]

        self.assertEqual(payload["symbol"], "AAPL")
        self.assertEqual(payload["qty"], "1")
        self.assertEqual(payload["limit_price"], "1.00")

        self.submit.assert_not_called()

    def test_discard_preview(self):
        app = self.launch()
        self.preview(app)

        self.button(app, "Discard preview").click().run()

        self.assertFalse(app.exception)
        self.assertNotIn(
            "mm_paper_preview", app.session_state
        )
        self.submit.assert_not_called()

    def test_invalid_order_rejected(self):
        app = self.launch()
        self.preview(app, price="-10")

        self.assertTrue(app.error)
        self.assertNotIn(
            "mm_paper_preview", app.session_state
        )
        self.submit.assert_not_called()

    def test_explicit_confirmation(self):
        os.environ["MARKETMIND_ENABLE_PAPER_ORDERS"] = "1"

        app = self.launch()
        self.preview(app)

        self.submit.assert_not_called()

        self.button(app, "Confirm paper order").click().run()

        self.assertFalse(app.exception)
        self.submit.assert_called_once()

        self.assertTrue(
            self.submit.call_args.kwargs["confirmed"]
        )

        self.assertNotIn(
            "mm_paper_preview", app.session_state
        )


if __name__ == "__main__":
    unittest.main()
