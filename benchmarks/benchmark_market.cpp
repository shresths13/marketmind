#include "marketmind/simulation.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <vector>

using namespace marketmind;
using namespace hft;

using Clock = std::chrono::steady_clock;
using Samples = std::vector<double>;

void require(bool ok, const char* message) {
    if (!ok) {
        throw std::runtime_error(message);
    }
}

double elapsed_ns(
    Clock::time_point start,
    Clock::time_point end
) {
    return std::chrono::duration<double, std::nano>(
        end - start
    ).count();
}

double percentile(const Samples& sorted, double p) {
    auto index = static_cast<std::size_t>(
        std::ceil(p * sorted.size())
    );

    return sorted.at(
        std::max<std::size_t>(1, index) - 1
    );
}

void report(
    const char* workload,
    int trial,
    const char* metric,
    Samples samples
) {
    std::sort(samples.begin(), samples.end());

    const double total = std::accumulate(
        samples.begin(), samples.end(), 0.0
    );

    require(total > 0, "Invalid measured duration");

    std::cout
        << workload << ','
        << trial << ','
        << metric << ','
        << samples.size() << ','
        << total / samples.size() / 1000.0 << ','
        << percentile(samples, 0.50) / 1000.0 << ','
        << percentile(samples, 0.95) / 1000.0 << ','
        << percentile(samples, 0.99) / 1000.0 << ','
        << samples.size() * 1e9 / total
        << '\n';
}

struct Workload {
    const char* name;
    int history;
    int active;
};

class Benchmark {
public:
    Benchmark() {
        simulation.register_agent(1, {1000000, 1000});
        simulation.register_agent(2, {1000000, 1000});
        simulation.register_agent(3, {1000000, 0});
    }

    OrderId submit(
        AgentId agent,
        Side side,
        Price price,
        bool expect_trade,
        OrderId expected_seller,
        Samples* samples = nullptr
    ) {
        const OrderId id = next_id++;

        simulation.schedule(
            ++timestamp,
            0,
            SubmitOrder{
                agent,
                {id, side, OrderType::Limit, price, 1}
            }
        );

        const auto start = Clock::now();

        auto result = simulation.step();

        const auto end = Clock::now();

        if (samples) {
            samples->push_back(elapsed_ns(start, end));
        }

        require(result.has_value(), "Missing event");

        require(
            result->outcome == EventOutcome::Submitted,
            "Benchmark order rejected"
        );

        if (expect_trade) {
            require(
                result->trades.size() == 1,
                "Expected one execution"
            );

            const auto& trade = result->trades.front();

            require(
                trade.buy_order_id == id &&
                trade.sell_order_id == expected_seller &&
                trade.price == price &&
                trade.quantity == 1,
                "Unexpected execution"
            );
        } else {
            require(
                result->trades.empty(),
                "Unexpected trade"
            );
        }

        return id;
    }

    void trade_pair(
        int index,
        Samples* samples = nullptr
    ) {
        const AgentId seller = index % 2 == 0 ? 1 : 2;
        const AgentId buyer = seller == 1 ? 2 : 1;

        const auto sell_id = submit(
            seller, Side::Sell, 100,
            false, 0, samples
        );

        submit(
            buyer, Side::Buy, 100,
            true, sell_id, samples
        );
    }

    Simulation simulation;

private:
    Timestamp timestamp = 0;
    OrderId next_id = 1;
};

void run(const Workload& workload, int trial) {
    Benchmark benchmark;

    for (int i = 0; i < workload.history / 2; ++i) {
        benchmark.trade_pair(i);
    }

    for (int i = 0; i < workload.active; ++i) {
        benchmark.submit(
            3, Side::Buy, 90, false, 0
        );
    }

    Samples events;
    events.reserve(256);

    for (int i = 0; i < 128; ++i) {
        benchmark.trade_pair(i, &events);
    }

    auto& simulation = benchmark.simulation;
    const auto& market = simulation.market();

    require(
        market.ledger_reconciles(),
        "Ledger conservation failed"
    );

    require(
        market.account(1) == Account{1000000, 1000} &&
        market.account(2) == Account{1000000, 1000},
        "Round-trip balances changed"
    );

    require(
        market.available(3) ==
            Account{1000000 - 90 * workload.active, 0},
        "Outstanding reservations mismatch"
    );

    const auto state = market.exchange_snapshot();

    require(
        state.resting_orders.size() ==
            static_cast<std::size_t>(workload.active),
        "Unexpected resting order count"
    );

    require(
        state.seen_ids.size() ==
            static_cast<std::size_t>(
                workload.history + workload.active + 256
            ),
        "Historical ID count mismatch"
    );

    simulation.schedule(
        simulation.now() + 1,
        0,
        CancelOrder{1, 0}
    );

    Samples captures;
    Samples restores;

    captures.reserve(30);
    restores.reserve(30);

    for (int i = 0; i < 30; ++i) {
        const auto a = Clock::now();

        const auto checkpoint = simulation.checkpoint();

        const auto b = Clock::now();

        auto branch = Simulation::from_checkpoint(
            checkpoint
        );

        const auto c = Clock::now();

        captures.push_back(elapsed_ns(a, b));
        restores.push_back(elapsed_ns(b, c));

        require(
            branch->now() == simulation.now() &&
            branch->pending() == 1,
            "Checkpoint scheduler mismatch"
        );

        require(
            branch->market().account(1) ==
                market.account(1) &&
            branch->market().available(3) ==
                market.available(3),
            "Checkpoint accounting mismatch"
        );

        require(
            branch->market().ledger_reconciles(),
            "Restored ledger mismatch"
        );

        auto result = branch->step();

        require(
            result &&
            result->outcome ==
                EventOutcome::CancellationRejected,
            "Restored continuation mismatch"
        );

        require(
            simulation.pending() == 1,
            "Branch modified original"
        );
    }

    report(workload.name, trial, "event_step", events);
    report(workload.name, trial, "checkpoint_capture", captures);
    report(workload.name, trial, "checkpoint_restore", restores);
}

int main() {
    try {
        std::cout << std::fixed << std::setprecision(3);

        std::cout
            << "workload,trial,metric,samples,"
            << "mean_us,p50_us,p95_us,p99_us,"
            << "timed_ops_per_sec\n";

        const Workload workloads[]{
            {"fresh", 0, 0},
            {"moderate_history", 1024, 0},
            {"large_history", 4096, 0},
            {"deep_book", 4096, 512}
        };

        for (const auto& workload : workloads) {
            for (int trial = 1; trial <= 3; ++trial) {
                run(workload, trial);
            }
        }

        std::cerr
            << "All benchmark correctness checks passed\n";

        return 0;

    } catch (const std::exception& e) {
        std::cerr << "BENCHMARK FAILED: "
                  << e.what() << '\n';

        return 1;
    }
}
