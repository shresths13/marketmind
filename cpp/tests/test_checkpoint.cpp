#include "marketmind/simulation.hpp"

#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using namespace marketmind;
using namespace hft;

void require(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

template<class E, class F>
void rejects(F action) {
    try {
        action();
    } catch (const E&) {
        return;
    }

    throw std::runtime_error("Expected rejection");
}

Order limit(OrderId id, Side side, Price p, Quantity q) {
    return {id, side, OrderType::Limit, p, q};
}

EventResult take(Simulation& simulation) {
    auto result = simulation.step();

    require(result.has_value(), "Missing event");

    return std::move(*result);
}

void setup(Simulation& simulation) {
    simulation.register_agent(1, {10000, 0});
    simulation.register_agent(2, {0, 20});
    simulation.register_agent(3, {10000, 0});

    simulation.schedule(
        10, 1,
        SubmitOrder{2, limit(1, Side::Sell, 90, 10)}
    );

    simulation.schedule(
        20, 0,
        SubmitOrder{1, limit(2, Side::Buy, 100, 6)}
    );

    simulation.schedule(
        30, 0,
        CancelOrder{2, 1}
    );
}

std::string drain_trace(Simulation& simulation) {
    std::ostringstream out;

    while (auto result = simulation.step()) {
        const auto& key = result->event.key;

        out << key.timestamp << ','
            << key.priority << ','
            << key.sequence << ','
            << static_cast<int>(result->outcome);

        if (const auto* submit =
                std::get_if<SubmitOrder>(
                    &result->event.payload)) {

            const auto& order = submit->order;

            out << ",submit,"
                << submit->agent_id << ','
                << order.id << ','
                << static_cast<int>(order.side) << ','
                << static_cast<int>(order.type) << ','
                << order.price << ','
                << order.quantity;
        } else {
            const auto& cancel =
                std::get<CancelOrder>(
                    result->event.payload
                );

            out << ",cancel,"
                << cancel.agent_id << ','
                << cancel.order_id;
        }

        for (const auto& trade : result->trades) {
            out << ",trade,"
                << trade.buy_order_id << ','
                << trade.sell_order_id << ','
                << trade.price << ','
                << trade.quantity;
        }

        out << '\n';
    }

    for (AgentId id : {1, 2, 3}) {
        const auto balance =
            simulation.market().account(id);

        const auto available =
            simulation.market().available(id);

        out << "account,"
            << id << ','
            << balance.cash << ','
            << balance.inventory << ','
            << available.cash << ','
            << available.inventory << '\n';
    }

    const auto exchange =
        simulation.market().exchange_snapshot();

    for (const auto& order : exchange.resting_orders) {
        out << "resting,"
            << order.id << ','
            << static_cast<int>(order.side) << ','
            << static_cast<int>(order.type) << ','
            << order.price << ','
            << order.quantity << '\n';
    }

    for (auto id : exchange.seen_ids) {
        out << "seen," << id << '\n';
    }

    require(
        simulation.market().ledger_reconciles(),
        "Financial reconciliation failed"
    );

    return out.str();
}

void test_exact_continuation() {
    Simulation original;
    setup(original);

    take(original);

    const auto saved = original.checkpoint();

    auto branch = Simulation::from_checkpoint(saved);

    require(branch->now() == 10, "Clock not restored");
    require(branch->pending() == 2, "Queue not restored");

    require(
        branch->market().available(2) == Account{0, 10},
        "Reservation not restored"
    );

    const auto payload =
        SubmitOrder{3, limit(3, Side::Buy, 95, 2)};

    const auto original_key =
        original.schedule(20, 0, payload);

    const auto restored_key =
        branch->schedule(20, 0, payload);

    require(
        original_key == restored_key &&
        restored_key.sequence == 3,
        "Sequence counter not restored"
    );

    const auto original_trace = drain_trace(original);

    require(
        drain_trace(*branch) == original_trace,
        "Continuation differs after restoration"
    );

    require(
        branch->market().account(1) == Account{9460, 6},
        "Buyer settlement mismatch"
    );

    require(
        branch->market().account(2) == Account{720, 12},
        "Seller settlement mismatch"
    );

    require(
        branch->market().account(3) == Account{9820, 2},
        "Second buyer settlement mismatch"
    );

    for (int i = 0; i < 100; ++i) {
        auto replay = Simulation::from_checkpoint(saved);

        replay->schedule(20, 0, payload);

        require(
            drain_trace(*replay) == original_trace,
            "Repeated checkpoint replay diverged"
        );
    }
}

void test_counterfactual_isolation() {
    Simulation original;
    setup(original);

    take(original);

    const auto saved = original.checkpoint();

    auto baseline =
        Simulation::from_checkpoint(saved);

    auto intervention =
        Simulation::from_checkpoint(saved);

    intervention->schedule(
        15, 0,
        CancelOrder{2, 1}
    );

    const auto baseline_trace = drain_trace(*baseline);
    const auto altered_trace = drain_trace(*intervention);

    require(
        baseline_trace != altered_trace,
        "Intervention did not alter trajectory"
    );

    require(
        baseline->market().account(1) ==
            Account{9460, 6},
        "Unexpected baseline outcome"
    );

    require(
        intervention->market().account(1) ==
            Account{10000, 0},
        "Counterfactual execution mismatch"
    );

    require(
        intervention->market().available(1) ==
            Account{9400, 0},
        "Counterfactual reservation mismatch"
    );

    require(
        intervention->market().is_active(2),
        "Unexecuted buy order not resting"
    );

    require(
        original.now() == 10 &&
        original.pending() == 2 &&
        original.market().is_active(1),
        "Branch mutated original state"
    );

    require(
        drain_trace(original) == baseline_trace,
        "Baseline diverged from original"
    );
}

void test_causal_boundary_restoration() {
    Simulation original;
    setup(original);

    take(original);

    auto branch =
        Simulation::from_checkpoint(
            original.checkpoint()
        );

    rejects<std::invalid_argument>([&] {
        branch->schedule(9, 0, CancelOrder{2, 1});
    });

    rejects<std::invalid_argument>([&] {
        branch->schedule(10, 0, CancelOrder{2, 1});
    });

    rejects<std::logic_error>([&] {
        branch->register_agent(4, {100, 1});
    });

    const auto key =
        branch->schedule(10, 1, CancelOrder{2, 1});

    require(
        key.sequence == 3,
        "Rejected event consumed sequence"
    );

    require(
        take(*branch).outcome == EventOutcome::Cancelled,
        "Valid same-time event failed"
    );
}

void test_checkpoint_lifetime() {
    const auto saved = [] {
        Simulation temporary;
        setup(temporary);

        take(temporary);

        return temporary.checkpoint();
    }();

    auto restored =
        Simulation::from_checkpoint(saved);

    require(
        restored->market().is_active(1),
        "Restored exchange depends on source lifetime"
    );

    require(
        take(*restored).trades.size() == 1,
        "Restored execution failed"
    );

    require(
        take(*restored).outcome == EventOutcome::Cancelled,
        "Restored cancellation failed"
    );

    require(
        restored->market().ledger_reconciles(),
        "Detached checkpoint corrupted accounting"
    );
}

void test_initial_checkpoint() {
    Simulation original;
    setup(original);

    auto branch =
        Simulation::from_checkpoint(
            original.checkpoint()
        );

    branch->register_agent(4, {50, 2});

    require(
        branch->market().account(4) == Account{50, 2},
        "Pre-start registration failed"
    );

    rejects<std::out_of_range>([&] {
        static_cast<void>(
            original.market().account(4)
        );
    });

    require(branch->pending() == 3, "Initial queue lost");
    require(original.pending() == 3, "Original queue changed");
}

int main() {
    try {
        test_exact_continuation();
        test_counterfactual_isolation();
        test_causal_boundary_restoration();
        test_checkpoint_lifetime();
        test_initial_checkpoint();

        std::cout
            << "5 checkpoint test cases passed\n"
            << "100 restored continuation traces matched\n"
            << "Counterfactual branch isolation verified\n"
            << "Checkpoint lifetime independence verified\n";

        return 0;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
