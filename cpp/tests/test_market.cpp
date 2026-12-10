#include "marketmind/market.hpp"

#include <iostream>
#include <stdexcept>
#include <tuple>

using namespace marketmind;
using namespace hft;

void require(bool ok, const char* message) {
    if (!ok) {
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

auto fields(const Order& order) {
    return std::make_tuple(
        order.id,
        order.side,
        order.type,
        order.price,
        order.quantity
    );
}

bool equivalent(
    const OrderBookSnapshot& a,
    const OrderBookSnapshot& b
) {
    if (a.seen_ids != b.seen_ids ||
        a.resting_orders.size() != b.resting_orders.size()) {
        return false;
    }

    for (std::size_t i = 0; i < a.resting_orders.size(); ++i) {
        if (fields(a.resting_orders[i]) !=
            fields(b.resting_orders[i])) {
            return false;
        }
    }

    return true;
}

void fund(Market& market) {
    market.register_agent(1, {10000, 10});
    market.register_agent(2, {10000, 20});
    market.register_agent(3, {10000, 20});
}

void test_multi_level_execution() {
    Market market;
    fund(market);

    require(
        market.submit(
            2, limit(10, Side::Sell, 90, 4)
        ).empty(),
        "Unexpected execution"
    );

    require(
        market.submit(
            3, limit(11, Side::Sell, 95, 6)
        ).empty(),
        "Unexpected execution"
    );

    auto trades = market.submit(
        1, limit(12, Side::Buy, 100, 8)
    );

    require(trades.size() == 2, "Expected two trades");

    require(
        trades[0].price == 90 &&
        trades[0].quantity == 4 &&
        trades[0].sell_order_id == 10,
        "First execution mismatch"
    );

    require(
        trades[1].price == 95 &&
        trades[1].quantity == 4 &&
        trades[1].sell_order_id == 11,
        "Second execution mismatch"
    );

    require(
        market.account(1) == Account{9260, 18},
        "Buyer balance mismatch"
    );

    require(
        market.account(2) == Account{10360, 16},
        "First seller balance mismatch"
    );

    require(
        market.account(3) == Account{10380, 16},
        "Second seller balance mismatch"
    );

    require(
        market.available(3) == Account{10380, 14},
        "Remaining reservation mismatch"
    );

    require(
        !market.is_active(10) &&
        market.is_active(11) &&
        !market.is_active(12),
        "Resting order state mismatch"
    );

    require(market.ledger_reconciles(), "Conservation failed");
}

void test_capital_and_cancellation() {
    Market market;
    fund(market);

    static_cast<void>(market.submit(
        1, limit(1, Side::Buy, 100, 70)
    ));

    const auto before = market.exchange_snapshot();

    rejects<std::invalid_argument>([&] {
        static_cast<void>(market.submit(
            1, limit(2, Side::Buy, 100, 40)
        ));
    });

    require(
        equivalent(before, market.exchange_snapshot()),
        "Rejected order changed exchange"
    );

    require(
        market.available(1) == Account{3000, 10},
        "Rejected order changed reservations"
    );

    require(!market.cancel(2, 1), "Foreign cancellation");
    require(!market.cancel(1, 99), "Unknown cancellation");
    require(market.cancel(1, 1), "Owner cancellation failed");

    require(
        market.available(1) == Account{10000, 10},
        "Cancellation did not release capital"
    );

    require(!market.is_active(1), "Order still active");
    require(market.ledger_reconciles(), "Conservation failed");
}

void test_partial_buy_price_improvement() {
    Market market;
    fund(market);

    static_cast<void>(market.submit(
        2, limit(1, Side::Sell, 90, 4)
    ));

    auto trades = market.submit(
        1, limit(2, Side::Buy, 100, 10)
    );

    require(trades.size() == 1, "Expected partial execution");

    require(
        market.account(1) == Account{9640, 14},
        "Partial buyer settlement mismatch"
    );

    require(
        market.available(1) == Account{9040, 14},
        "Price improvement not released"
    );

    require(market.is_active(2), "Remainder missing");
    require(market.cancel(1, 2), "Remainder cancel failed");

    require(
        market.available(1) == Account{9640, 14},
        "Remaining capital not released"
    );
}

void test_historical_id_rejection() {
    Market market;
    fund(market);

    static_cast<void>(market.submit(
        1, limit(1, Side::Buy, 100, 5)
    ));

    require(market.cancel(1, 1), "Cancel failed");

    const auto before = market.exchange_snapshot();

    rejects<std::invalid_argument>([&] {
        static_cast<void>(market.submit(
            1, limit(1, Side::Buy, 100, 5)
        ));
    });

    require(
        equivalent(before, market.exchange_snapshot()),
        "Duplicate order changed exchange"
    );

    require(
        market.available(1) == Account{10000, 10},
        "Duplicate order leaked capital"
    );
}

void test_atomic_multi_fill_rollback() {
    Market market;
    fund(market);

    static_cast<void>(market.submit(
        2, limit(1, Side::Sell, 90, 2)
    ));

    static_cast<void>(market.submit(
        1, limit(2, Side::Sell, 95, 2)
    ));

    const auto before = market.exchange_snapshot();

    const auto buyer_before = market.account(1);
    const auto seller_before = market.account(2);

    const auto buyer_available = market.available(1);
    const auto seller_available = market.available(2);

    // The first fill is valid. The second would be
    // a self-trade. Both must be discarded.

    rejects<std::invalid_argument>([&] {
        static_cast<void>(market.submit(
            1, limit(3, Side::Buy, 100, 4)
        ));
    });

    require(
        equivalent(before, market.exchange_snapshot()),
        "Rollback did not restore exchange"
    );

    require(
        market.account(1) == buyer_before &&
        market.account(2) == seller_before,
        "Rollback leaked settlement changes"
    );

    require(
        market.available(1) == buyer_available &&
        market.available(2) == seller_available,
        "Rollback leaked reservation changes"
    );

    require(
        market.is_active(1) &&
        market.is_active(2) &&
        !market.is_active(3),
        "Rollback changed order lifecycle"
    );

    // A rejected transaction must not consume its ID.

    auto trades = market.submit(
        1, limit(3, Side::Buy, 90, 2)
    );

    require(trades.size() == 1, "Valid retry failed");

    require(
        trades.front().sell_order_id == 1,
        "Wrong execution after rollback"
    );

    require(market.is_active(2), "Own sell order lost");
    require(market.ledger_reconciles(), "Conservation failed");
}

void test_invalid_order_rejection() {
    Market market;
    fund(market);

    const auto before = market.exchange_snapshot();

    rejects<std::out_of_range>([&] {
        static_cast<void>(market.submit(
            99, limit(1, Side::Buy, 100, 1)
        ));
    });

    rejects<std::invalid_argument>([&] {
        static_cast<void>(market.submit(
            1, {1, Side::Buy, OrderType::Market, 0, 1}
        ));
    });

    rejects<std::invalid_argument>([&] {
        static_cast<void>(market.submit(
            1, limit(1, Side::Sell, 100, 11)
        ));
    });

    require(
        equivalent(before, market.exchange_snapshot()),
        "Invalid order changed market"
    );

    require(
        market.account(1) == Account{10000, 10},
        "Invalid order changed balances"
    );

    require(market.ledger_reconciles(), "Conservation failed");
}


void test_incremental_history_integrity() {
    Market market;
    fund(market);

    std::vector<OrderId> history;

    for (OrderId i = 0; i < 64; ++i) {
        AgentId seller = i % 2 == 0 ? 1 : 2;
        AgentId buyer = seller == 1 ? 2 : 1;

        OrderId sell_id = 2 * i + 1;
        OrderId buy_id = sell_id + 1;

        require(
            market.submit(
                seller,
                limit(sell_id, Side::Sell, 100, 1)
            ).empty(),
            "Unexpected resting order execution"
        );

        auto trades = market.submit(
            buyer,
            limit(buy_id, Side::Buy, 100, 1)
        );

        require(
            trades.size() == 1 &&
            trades[0].sell_order_id == sell_id &&
            trades[0].buy_order_id == buy_id,
            "Historical workload execution mismatch"
        );

        history.push_back(sell_id);
        history.push_back(buy_id);

        require(
            market.exchange_snapshot().seen_ids == history,
            "Historical IDs lost during transfer"
        );
    }

    require(
        market.account(1) == Account{10000, 10} &&
        market.account(2) == Account{10000, 20},
        "Alternating trades changed balances"
    );

    static_cast<void>(market.submit(
        1, limit(129, Side::Buy, 90, 2)
    ));

    history.push_back(129);

    auto before = market.exchange_snapshot();

    // Reject reuse of a completed order ID.
    rejects<std::invalid_argument>([&] {
        static_cast<void>(market.submit(
            3, limit(1, Side::Buy, 90, 1)
        ));
    });

    // Reject reuse of an active order ID.
    rejects<std::invalid_argument>([&] {
        static_cast<void>(market.submit(
            3, limit(129, Side::Buy, 90, 1)
        ));
    });

    require(
        equivalent(before, market.exchange_snapshot()),
        "Duplicate rejection altered exchange"
    );

    require(
        market.available(3) == Account{10000, 20},
        "Duplicate rejection altered available funds"
    );

    const auto saved = market.checkpoint();

    Market branch;
    branch.restore(saved);

    require(branch.cancel(1, 129), "Branch cancel failed");

    require(
        branch.exchange_snapshot().seen_ids == history,
        "Cancellation lost historical IDs"
    );

    require(
        market.is_active(129),
        "Branch cancellation affected source"
    );

    rejects<std::invalid_argument>([&] {
        static_cast<void>(branch.submit(
            1, limit(129, Side::Buy, 90, 1)
        ));
    });

    static_cast<void>(branch.submit(
        1, limit(130, Side::Buy, 90, 1)
    ));

    require(
        market.exchange_snapshot().seen_ids == history,
        "Branch submission changed source history"
    );

    require(
        branch.exchange_snapshot().seen_ids.size() ==
            history.size() + 1,
        "Branch history did not grow"
    );

    require(
        branch.ledger_reconciles() &&
        market.ledger_reconciles(),
        "Financial conservation failed"
    );

    std::cout
        << "Incremental history integrity verified\n";
}

int main() {
    try {
        test_multi_level_execution();
        test_capital_and_cancellation();
        test_partial_buy_price_improvement();
        test_historical_id_rejection();
        test_atomic_multi_fill_rollback();
        test_invalid_order_rejection();
        test_incremental_history_integrity();

        std::cout
            << "7 integrated market test cases passed\n"
            << "Multi-level settlement verified\n"
            << "Atomic multi-fill rollback verified\n";

        return 0;
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
