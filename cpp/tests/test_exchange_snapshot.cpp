#include "order_book.hpp"

#include <iostream>
#include <stdexcept>
#include <tuple>

using namespace hft;

void require(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

template<class F>
void rejects(F action) {
    try {
        action();
    } catch (const std::invalid_argument&) {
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

int main() {
    try {
        // 1. Empty exchange round trip.

        OrderBook empty;

        auto restored_empty =
            OrderBook::from_snapshot(empty.snapshot());

        require(
            equivalent(empty.snapshot(),
                       restored_empty->snapshot()),
            "Empty round trip failed"
        );

        // 2. Nontrivial market state with partial fills,
        // cancellations and historical order IDs.

        OrderBook original;

        original.submit(limit(11, Side::Sell, 105, 4));
        original.submit(limit(12, Side::Sell, 105, 6));
        original.submit(limit(13, Side::Sell, 110, 3));
        original.submit(limit(21, Side::Buy, 100, 5));
        original.submit(limit(22, Side::Buy, 99, 2));

        require(original.cancel(22), "Initial cancellation");

        original.submit({
            30, Side::Buy, OrderType::Market, 0, 2
        });

        const auto state = original.snapshot();

        require(
            state.resting_orders.size() == 4,
            "Incorrect snapshot size"
        );

        require(
            state.resting_orders[0].id == 21 &&
            state.resting_orders[1].id == 11 &&
            state.resting_orders[2].id == 12 &&
            state.resting_orders[3].id == 13,
            "Incorrect canonical order"
        );

        require(
            state.resting_orders[1].quantity == 2,
            "Partial fill not preserved"
        );

        require(
            state.seen_ids ==
                std::vector<OrderId>{11, 12, 13, 21, 22, 30},
            "Historical IDs lost"
        );

        auto baseline = OrderBook::from_snapshot(state);
        auto alternative = OrderBook::from_snapshot(state);

        require(
            equivalent(state, baseline->snapshot()),
            "Snapshot round trip failed"
        );

        require(
            baseline->best_bid() == 100 &&
            baseline->best_ask() == 105 &&
            baseline->spread() == 5,
            "Market state not restored"
        );

        // 3. Previously cancelled or executed IDs remain used.

        rejects([&] {
            baseline->submit(limit(22, Side::Buy, 99, 1));
        });

        rejects([&] {
            baseline->submit(limit(30, Side::Buy, 99, 1));
        });

        require(
            equivalent(state, baseline->snapshot()),
            "Duplicate rejection changed state"
        );

        // 4. FIFO matching survives reconstruction.

        auto trades = baseline->submit(
            limit(31, Side::Buy, 105, 4)
        );

        require(
            trades.size() == 2,
            "Expected two FIFO executions"
        );

        require(
            trades[0].sell_order_id == 11 &&
            trades[0].quantity == 2 &&
            trades[1].sell_order_id == 12 &&
            trades[1].quantity == 2,
            "Restored FIFO priority violated"
        );

        // 5. Cancellation index points to restored lists.

        require(
            alternative->cancel(11),
            "Restored cancellation index failed"
        );

        trades = alternative->submit(
            limit(31, Side::Buy, 105, 4)
        );

        require(
            trades.size() == 1 &&
            trades[0].sell_order_id == 12 &&
            trades[0].quantity == 4,
            "Alternative execution mismatch"
        );

        // 6. Branches must not share mutable state.

        require(
            equivalent(state, original.snapshot()),
            "Branch mutated original exchange"
        );

        require(
            !equivalent(baseline->snapshot(),
                        alternative->snapshot()),
            "Independent branches did not diverge"
        );

        // 7. Original can be destroyed without invalidating
        // the reconstructed exchange.

        std::unique_ptr<OrderBook> detached;

        {
            OrderBook temporary;

            temporary.submit(
                limit(100, Side::Buy, 99, 10)
            );

            detached = OrderBook::from_snapshot(
                temporary.snapshot()
            );
        }

        require(
            detached->cancel(100),
            "Restored index depends on original lifetime"
        );

        require(
            !detached->best_bid(),
            "Detached cancellation failed"
        );

        // 8. Malformed snapshot rejection.

        auto invalid = state;

        invalid.seen_ids.clear();

        rejects([&] {
            static_cast<void>(OrderBook::from_snapshot(invalid));
        });

        invalid = state;
        invalid.seen_ids.push_back(30);

        rejects([&] {
            static_cast<void>(OrderBook::from_snapshot(invalid));
        });

        invalid = state;
        invalid.resting_orders[1].quantity = 0;

        rejects([&] {
            static_cast<void>(OrderBook::from_snapshot(invalid));
        });

        invalid = state;
        invalid.resting_orders.insert(
            invalid.resting_orders.begin(),
            invalid.resting_orders.front()
        );

        rejects([&] {
            static_cast<void>(OrderBook::from_snapshot(invalid));
        });

        invalid = state;
        invalid.resting_orders[0].price = 106;

        rejects([&] {
            static_cast<void>(OrderBook::from_snapshot(invalid));
        });

        invalid = state;
        std::swap(
            invalid.resting_orders[0],
            invalid.resting_orders[1]
        );

        rejects([&] {
            static_cast<void>(OrderBook::from_snapshot(invalid));
        });

        invalid = state;
        invalid.resting_orders[1].type = OrderType::Market;

        rejects([&] {
            static_cast<void>(OrderBook::from_snapshot(invalid));
        });

        require(
            equivalent(state, original.snapshot()),
            "Invalid snapshot affected original"
        );

        std::cout
            << "Snapshot round-trip tests passed\n"
            << "FIFO and historical ID preservation passed\n"
            << "Iterator reconstruction passed\n"
            << "Counterfactual branch isolation passed\n"
            << "Malformed snapshot rejection passed\n";

        return 0;

    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
