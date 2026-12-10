import unittest

from fastapi.testclient import TestClient

from marketmind.api.app import app


BASE = {
    "scenario": "Evolutionary stress-test failure",
    "policy": "Original Q-learning",
    "step": 0,
    "action": "AGGRESSIVE",
}


class ResearchAPITests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()

    def execute(self, **changes):
        return self.client.post(
            "/v1/replay",
            json={**BASE, **changes},
        )

    def test_health(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["status"], "ok"
        )

    def test_catalogs(self):
        scenarios = self.client.get(
            "/v1/scenarios"
        ).json()

        policies = self.client.get(
            "/v1/policies"
        ).json()

        self.assertEqual(len(scenarios), 2)
        self.assertEqual(len(policies), 5)

    def test_native_counterfactual(self):
        response = self.execute()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertAlmostEqual(
            data["original_shortfall"], 43
        )

        self.assertAlmostEqual(
            data["counterfactual_shortfall"], 7
        )

        self.assertAlmostEqual(
            data["savings"], 36
        )

        self.assertTrue(data["completed"])
        self.assertTrue(data["hindsight"])
        self.assertTrue(
            data["original_replay_verified"]
        )

        self.assertEqual(
            data["counterfactual_trace"][-1][
                "remaining"
            ],
            0,
        )

    def test_original_action_reproduction(self):
        response = self.execute(action="PASSIVE")

        self.assertEqual(response.status_code, 200)

        self.assertAlmostEqual(
            response.json()["savings"], 0
        )

    def test_repeatability_and_isolation(self):
        first = self.execute().json()

        self.execute(action="WAIT")

        second = self.execute().json()

        self.assertEqual(first, second)

    def test_unknown_scenario(self):
        response = self.execute(
            scenario="nonexistent"
        )

        self.assertEqual(response.status_code, 404)

    def test_unknown_policy(self):
        response = self.execute(
            policy="nonexistent"
        )

        self.assertEqual(response.status_code, 404)

    def test_invalid_input_types(self):
        for step in (-1, 8, True, "0", 1.5):
            with self.subTest(step=step):
                response = self.execute(step=step)

                self.assertEqual(
                    response.status_code, 422
                )

    def test_unknown_action(self):
        response = self.execute(action="INVALID")

        self.assertEqual(response.status_code, 422)

    def test_unexpected_fields(self):
        response = self.execute(extra="invalid")

        self.assertEqual(response.status_code, 422)

    def test_terminal_action_rejected(self):
        response = self.execute(
            step=7, action="WAIT"
        )

        self.assertEqual(response.status_code, 422)

    def test_completed_policy_rewind(self):
        response = self.execute(
            policy="Immediate aggressive",
            step=7,
        )

        self.assertEqual(response.status_code, 422)

    def test_openapi_contract(self):
        response = self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "/v1/replay",
            response.json()["paths"],
        )

    def test_every_policy(self):
        policies = self.client.get(
            "/v1/policies"
        ).json()

        for policy in policies:
            with self.subTest(policy=policy["name"]):
                response = self.execute(
                    policy=policy["name"]
                )

                self.assertEqual(
                    response.status_code, 200
                )

                self.assertTrue(
                    response.json()["completed"]
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
