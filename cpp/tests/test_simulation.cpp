#include "marketmind/simulation.hpp"

#include <iostream>
#include <limits>
#include <stdexcept>
#include <tuple>
#include <vector>

using namespace marketmind;
using namespace hft;

void require(bool ok, const char* message) {
    if (!ok) {
        throw std::runtime_error(message);
    }
}

Order limit(OrderId id, Side side, Price p, Quantity q) {
    return {id, side, OrderType::Limit, p, q};
}

EventResult take(Simulation& simulation) {
    auto result = simulation.step();

    require(result.has_value(), "Missing event result");

    return std::move(*result);
}

void fund(Simulation& simulation) {
    simulation.register_agent(1, {10000, 0});
    simulation.register_agent(2, {0, 20});
}

void test_event_lifecycle() {
    Simulation simulation;
    fund(simulation);

    require(!simulation.step(), "Empty simulation");

    simulation.schedule(
        20, 0,
        SubmitOrder{1, limit(2, Side::Buy, 100, 6)}
    );

    simulation.schedule(
        10, 0,
        SubmitOrder{2, limit(1, Side::Sell, 90, 10)}
    );

    simulation.schedule(25, 0, CancelOrder{1, 1});
    simulation.schedule(30, 0, CancelOrder{2, 1});

    auto sell = take(simulation);

    require(sell.event.key.timestamp == 10, "Sell ordering");

    require(
        sell.outcome == EventOutcome::Submitted &&
        sell.trades.empty(),
        "Sell outcome"
    );

    auto buy = take(simulation);

    require(buy.event.key.timestamp == 20, "Buy ordering");
    require(buy.trades.size() == 1, "Expected execution");

    require(
        buy.trades[0].price == 90 &&
        buy.trades[0].quantity == 6,
        "Trade mismatch"
    );

    require(
        take(simulation).outcome ==
            EventOutcome::CancellationRejected,
        "Foreign cancellation"
    );

    require(
        take(simulation).outcome == EventOutcome::Cancelled,
        "Owner cancellation"
    );

    require(
        simulation.market().account(1) == Account{9460, 6},
        "Buyer account"
    );

    require(
        simulation.market().account(2) == Account{540, 14},
        "Seller account"
    );

    require(
        simulation.market().available(2) ==
            simulation.market().account(2),
        "Reservation not released"
    );

    require(
        simulation.market().ledger_reconciles(),
        "Conservation failed"
    );

    require(simulation.now() == 30, "Final timestamp");
    require(simulation.pending() == 0, "Undrained events");
    require(!simulation.step(), "Unexpected event");
}

void test_rejected_events() {
    Simulation simulation;
    fund(simulation);

    simulation.schedule(
        1, 0,
        SubmitOrder{1, limit(1, Side::Buy, 100, 101)}
    );

    simulation.schedule(
        2, 0,
        SubmitOrder{99, limit(2, Side::Buy, 100, 1)}
    );

    simulation.schedule(
        3, 0,
        SubmitOrder{
            1,
            limit(3, Side::Buy,
                  std::numeric_limits<Price>::max(), 2)
        }
    );

    simulation.schedule(
        4, 0,
        SubmitOrder{1, limit(1, Side::Buy, 100, 1)}
    );

    require(
        take(simulation).outcome == EventOutcome::InvalidOrder,
        "Expected insufficient-capital rejection"
    );

    require(
        take(simulation).outcome == EventOutcome::UnknownAgent,
        "Expected unknown-agent rejection"
    );

    require(
        take(simulation).outcome ==
            EventOutcome::ArithmeticOverflow,
        "Expected overflow rejection"
    );

    require(
        take(simulation).outcome == EventOutcome::Submitted,
        "Valid retry failed"
    );

    require(simulation.now() == 4, "Rejection clock mismatch");

    require(
        simulation.market().available(1) == Account{9900, 0},
        "Rejection leaked reservations"
    );

    require(
        simulation.market().exchange_snapshot().seen_ids ==
            std::vector<OrderId>{1},
        "Rejected submissions consumed IDs"
    );
}

void test_registration_boundary() {
    Simulation simulation;
    fund(simulation);

    simulation.schedule(1, 0, CancelOrder{1, 99});

    static_cast<void>(take(simulation));

    bool rejected = false;

    try {
        simulation.register_agent(3, {100, 10});
    } catch (const std::logic_error&) {
        rejected = true;
    }

    require(rejected, "Late funding accepted");

    rejected = false;

    try {
        simulation.schedule(0, 0, CancelOrder{1, 99});
    } catch (const std::invalid_argument&) {
        rejected = true;
    }

    require(rejected, "Past event accepted");
    require(simulation.pending() == 0, "Invalid event queued");
}

using TraceEntry = std::tuple<
    Timestamp,
    std::uint32_t,
    std::uint64_t,
    EventOutcome,
    OrderId,
    OrderId,
    Price,
    Quantity
>;

std::vector<TraceEntry> run_trace() {
    Simulation simulation;
    fund(simulation);

    simulation.schedule(
        2, 0,
        SubmitOrder{1, limit(2, Side::Buy, 100, 3)}
    );

    simulation.schedule(
        1, 0,
        SubmitOrder{2, limit(1, Side::Sell, 90, 5)}
    );

    simulation.schedule(3, 0, CancelOrder{2, 1});

    std::vector<TraceEntry> trace;

    while (auto result = simulation.step()) {
        const auto& key = result->event.key;

        if (result->trades.empty()) {
            trace.emplace_back(
                key.timestamp,
                key.priority,
                key.sequence,
                result->outcome,
                0, 0, 0, 0
            );
        } else {
            for (const auto& trade : result->trades) {
                trace.emplace_back(
                    key.timestamp,
                    key.priority,
                    key.sequence,
                    result->outcome,
                    trade.buy_order_id,
                    trade.sell_order_id,
                    trade.price,
                    trade.quantity
                );
            }
        }
    }

    return trace;
}

void test_repeatability() {
    const auto reference = run_trace();

    require(reference.size() == 3, "Trace size mismatch");

    for (int i = 0; i < 100; ++i) {
        require(
            run_trace() == reference,
            "Deterministic outcome mismatch"
        );
    }
}

int main() {
    try {
        test_event_lifecycle();
        test_rejected_events();
        test_registration_boundary();
        test_repeatability();

        std::cout
            << "4 simulation test cases passed\n"
            << "Event-driven settlement verified\n"
            << "Rejected events preserved financial state\n"
            << "100 repeated outcome traces matched\n";

        return 0;

    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
