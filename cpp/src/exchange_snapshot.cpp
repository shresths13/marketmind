#include "order_book.hpp"

#include <algorithm>
#include <iterator>
#include <stdexcept>

namespace hft {

OrderBookSnapshot OrderBook::snapshot() const {
    OrderBookSnapshot state;

    state.resting_orders.reserve(active_orders_.size());

    // Price priority follows the ordered maps.
    // Time priority follows each level's linked list.
    auto capture = [&](const auto& levels) {
        for (const auto& [price, queue] : levels) {
            static_cast<void>(price);

            state.resting_orders.insert(
                state.resting_orders.end(),
                queue.begin(),
                queue.end()
            );
        }
    };

    capture(bids_);
    capture(asks_);

    state.seen_ids.assign(
        seen_ids_.begin(),
        seen_ids_.end()
    );

    // Hash table iteration order is not canonical.
    std::sort(
        state.seen_ids.begin(),
        state.seen_ids.end()
    );

    return state;
}

std::unique_ptr<OrderBook> OrderBook::from_snapshot(
    const OrderBookSnapshot& state
) {
    if (!std::is_sorted(
            state.seen_ids.begin(),
            state.seen_ids.end()) ||
        std::adjacent_find(
            state.seen_ids.begin(),
            state.seen_ids.end()
        ) != state.seen_ids.end()) {
        throw std::invalid_argument(
            "Historical IDs must be sorted and unique"
        );
    }

    auto book = std::make_unique<OrderBook>();

    book->seen_ids_.insert(
        state.seen_ids.begin(),
        state.seen_ids.end()
    );

    std::optional<Price> last_bid;
    std::optional<Price> last_ask;

    bool saw_ask = false;

    for (const auto& order : state.resting_orders) {
        if (order.type != OrderType::Limit ||
            order.price <= 0 ||
            order.quantity == 0 ||
            (order.side != Side::Buy &&
             order.side != Side::Sell)) {
            throw std::invalid_argument(
                "Invalid resting order"
            );
        }

        if (!book->seen_ids_.contains(order.id)) {
            throw std::invalid_argument(
                "Resting order missing from ID history"
            );
        }

        if (book->active_orders_.contains(order.id)) {
            throw std::invalid_argument(
                "Duplicate resting order ID"
            );
        }

        auto restore = [&](auto& levels) {
            auto& queue = levels[order.price];

            queue.push_back(order);

            book->active_orders_.emplace(
                order.id,
                OrderLocation{
                    order.side,
                    order.price,
                    std::prev(queue.end())
                }
            );
        };

        if (order.side == Side::Buy) {
            if (saw_ask ||
                (last_bid && order.price > *last_bid)) {
                throw std::invalid_argument(
                    "Noncanonical bid ordering"
                );
            }

            last_bid = order.price;
            restore(book->bids_);

        } else {
            if (last_ask && order.price < *last_ask) {
                throw std::invalid_argument(
                    "Noncanonical ask ordering"
                );
            }

            saw_ask = true;
            last_ask = order.price;
            restore(book->asks_);
        }
    }

    const auto bid = book->best_bid();
    const auto ask = book->best_ask();

    if (bid && ask && *bid >= *ask) {
        throw std::invalid_argument(
            "Snapshot contains a crossed order book"
        );
    }

    return book;
}

} // namespace hft
