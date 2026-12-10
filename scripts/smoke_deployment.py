"""Exercise running MarketMind services through real HTTP."""

import argparse
import json

from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--api", default="http://127.0.0.1:8001"
    )

    parser.add_argument(
        "--terminal", default="http://127.0.0.1:8503"
    )

    args = parser.parse_args()

    with urlopen(args.api + "/health", timeout=15) as r:
        assert json.load(r)["status"] == "ok"

    with urlopen(
        args.terminal + "/_stcore/health",
        timeout=15,
    ) as r:
        assert r.status == 200

    with urlopen(args.terminal, timeout=15) as r:
        assert r.status == 200
        assert len(r.read()) > 0

    print("Both HTTP services reachable.")

    def replay(action):
        body = {
            "scenario": "Evolutionary stress-test failure",
            "policy": "Original Q-learning",
            "step": 0,
            "action": action,
        }

        request = Request(
            args.api + "/v1/replay",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urlopen(request, timeout=30) as response:
            result = json.load(response)

        expected = 36 if action == "AGGRESSIVE" else 0

        assert result["original_shortfall"] == 43
        assert result["savings"] == expected
        assert result["completed"]
        assert result["original_replay_verified"]
        assert result["counterfactual_trace"][-1]["remaining"] == 0

        return result

    first = replay("AGGRESSIVE")

    actions = ["AGGRESSIVE", "WAIT", "PASSIVE"] * 10

    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(replay, actions))

    for action, result in zip(actions, responses):
        if action == "AGGRESSIVE":
            assert result == first

    assert replay("AGGRESSIVE") == first

    print("30 concurrently submitted requests passed.")
    print("Native replay result reproduced:")
    print("Original shortfall:", first["original_shortfall"])
    print("Alternative shortfall:", first["counterfactual_shortfall"])
    print("Realized savings:", first["savings"])
    print("Request isolation and repeatability verified.")
    print("Deployment smoke tests passed.")


if __name__ == "__main__":
    main()
