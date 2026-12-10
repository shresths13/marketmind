#include "order_book.hpp"
#include <algorithm>
#include <iterator>
#include <stdexcept>

namespace hft {

std::vector<Trade> OrderBook::submit(Order order) {
    if (order.quantity == 0 ||
        (order.type == OrderType::Limit && order.price <= 0)) {
        throw std::invalid_argument("Invalid order");
    }

    if (!seen_ids_.insert(order.id).second) {
        throw std::invalid_argument("Duplicate order ID");
    }

    std::vector<Trade> trades;

    auto match = [&](auto& opposite, auto crosses) {
        while (order.quantity > 0 && !opposite.empty()) {
            auto level = opposite.begin();

            if (order.type == OrderType::Limit &&
                !crosses(level->first)) {
                break;
            }

            auto& resting = level->second.front();
            const auto filled =
                std::min(order.quantity, resting.quantity);

            trades.push_back({
                order.side == Side::Buy ? order.id : resting.id,
                order.side == Side::Sell ? order.id : resting.id,
                resting.price,
                filled
            });

            order.quantity -= filled;
            resting.quantity -= filled;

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
        match(asks_, [&](Price price) {
            return order.price >= price;
        });

        if (order.quantity > 0 &&
            order.type == OrderType::Limit) {
            auto& queue = bids_[order.price];
            queue.push_back(order);
            active_orders_.emplace(
                order.id,
                OrderLocation{
                    Side::Buy,
                    order.price,
                    std::prev(queue.end())
                }
            );
        }
    } else {
        match(bids_, [&](Price price) {
            return order.price <= price;
        });

        if (order.quantity > 0 &&
            order.type == OrderType::Limit) {
            auto& queue = asks_[order.price];
            queue.push_back(order);
            active_orders_.emplace(
                order.id,
                OrderLocation{
                    Side::Sell,
                    order.price,
                    std::prev(queue.end())
                }
            );
        }
    }

    return trades;
}

}

namespace hft {

bool OrderBook::cancel(OrderId id) {
    auto found = active_orders_.find(id);

    if (found == active_orders_.end()) {
        return false;
    }

    const auto location = found->second;

    auto remove_order = [&](auto& levels) {
        auto level = levels.find(location.price);

        level->second.erase(location.position);

        if (level->second.empty()) {
            levels.erase(level);
        }
    };

    if (location.side == Side::Buy) {
        remove_order(bids_);
    } else {
        remove_order(asks_);
    }

    active_orders_.erase(found);
    return true;
}

}

namespace hft {

std::optional<Price> OrderBook::best_bid() const {
    if (bids_.empty()) return std::nullopt;
    return bids_.begin()->first;
}

std::optional<Price> OrderBook::best_ask() const {
    if (asks_.empty()) return std::nullopt;
    return asks_.begin()->first;
}

std::optional<Price> OrderBook::spread() const {
    auto bid = best_bid();
    auto ask = best_ask();

    if (!bid || !ask) return std::nullopt;
    return *ask - *bid;
}

template <typename Levels>
std::vector<PriceLevel> aggregate_depth(const Levels& levels) {
    std::vector<PriceLevel> result;

    for (const auto& [price, orders] : levels) {
        Quantity total = 0;

        for (const auto& order : orders) {
            total += order.quantity;
        }

        result.push_back({price, total, orders.size()});
    }

    return result;
}

std::vector<PriceLevel> OrderBook::bid_depth() const {
    return aggregate_depth(bids_);
}

std::vector<PriceLevel> OrderBook::ask_depth() const {
    return aggregate_depth(asks_);
}

}
