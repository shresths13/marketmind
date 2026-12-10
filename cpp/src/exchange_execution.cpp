#include "order_book.hpp"

#include <algorithm>
#include <iterator>
#include <stdexcept>

namespace hft {

std::vector<Trade> OrderBook::preview_limit(
    const Order& order
) const {
    if (order.type != OrderType::Limit ||
        order.quantity == 0 ||
        order.price <= 0 ||
        (order.side != Side::Buy &&
         order.side != Side::Sell)) {
        throw std::invalid_argument("Invalid limit order");
    }

    if (seen_ids_.contains(order.id)) {
        throw std::invalid_argument("Duplicate order ID");
    }

    std::vector<Trade> trades;
    auto remaining = order.quantity;

    auto preview = [&](const auto& levels) {
        for (const auto& [price, queue] : levels) {
            const bool crosses = order.side == Side::Buy
                ? order.price >= price
                : order.price <= price;

            if (!crosses) {
                break;
            }

            for (const auto& resting : queue) {
                const auto filled =
                    std::min(remaining, resting.quantity);

                trades.push_back({
                    order.side == Side::Buy
                        ? order.id : resting.id,
                    order.side == Side::Sell
                        ? order.id : resting.id,
                    resting.price,
                    filled
                });

                remaining -= filled;

                if (remaining == 0) {
                    return;
                }
            }
        }
    };

    if (order.side == Side::Buy) {
        preview(asks_);
    } else {
        preview(bids_);
    }

    return trades;
}

void OrderBook::commit_limit(
    const Order& order,
    const std::vector<Trade>& trades
) {
    // Private contract:
    // trades originate from preview_limit against this
    // unchanged exchange under sequential execution.

    Order remainder = order;

    for (const auto& trade : trades) {
        remainder.quantity -= trade.quantity;
    }

    auto accept_id = [&] {
        if (!seen_ids_.insert(order.id).second) {
            throw std::invalid_argument("Duplicate order ID");
        }
    };

    // Complete all potentially allocating operations
    // before mutating the existing opposite-side orders.

    auto prepare = [&](auto& levels) {
        auto [level, new_level] =
            levels.try_emplace(order.price);

        bool pushed = false;
        bool indexed = false;

        try {
            level->second.push_back(remainder);
            pushed = true;

            indexed = active_orders_.emplace(
                order.id,
                OrderLocation{
                    order.side,
                    order.price,
                    std::prev(level->second.end())
                }
            ).second;

            if (!indexed) {
                throw std::logic_error(
                    "Unexpected duplicate active order"
                );
            }

            accept_id();

        } catch (...) {
            if (indexed) {
                active_orders_.erase(order.id);
            }

            if (pushed) {
                level->second.pop_back();
            }

            if (new_level) {
                levels.erase(level);
            }

            throw;
        }
    };

    if (remainder.quantity != 0) {
        if (order.side == Side::Buy) {
            prepare(bids_);
        } else {
            prepare(asks_);
        }
    } else {
        accept_id();
    }

    // Commit phase: integer updates, erasure, and
    // destruction of existing trivial order values.
    // No new allocations are required.

    auto apply = [&](auto& opposite) {
        for (const auto& trade : trades) {
            auto level = opposite.begin();
            auto& resting = level->second.front();

            resting.quantity -= trade.quantity;

            if (resting.quantity == 0) {
                active_orders_.erase(resting.id);
                level->second.pop_front();
            }

            if (level->second.empty()) {
                opposite.erase(level);
            }
        }
    };

    if (order.side == Side::Buy) {
        apply(asks_);
    } else {
        apply(bids_);
    }
}

} // namespace hft
