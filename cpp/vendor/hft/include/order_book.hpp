#pragma once

#include "order.hpp"
#include <list>
#include <memory>
#include <functional>
#include <map>
#include <optional>
#include <cstddef>
#include <unordered_set>
#include <unordered_map>
#include <vector>

namespace marketmind { class Market; }

namespace hft {

struct PriceLevel {
    Price price;
    Quantity quantity;
    std::size_t order_count;
};

struct OrderBookSnapshot {
    std::vector<Order> resting_orders;
    std::vector<OrderId> seen_ids;
};

class OrderBook {
public:
    OrderBook() = default;

    [[nodiscard]] OrderBookSnapshot snapshot() const;

    [[nodiscard]] static std::unique_ptr<OrderBook>
    from_snapshot(const OrderBookSnapshot& state);

    OrderBook(const OrderBook&) = delete;
    OrderBook& operator=(const OrderBook&) = delete;
    std::vector<Trade> submit(Order order);
    bool cancel(OrderId id);

    bool is_active(OrderId id) const {
        return active_orders_.contains(id);
    }

    std::optional<Price> best_bid() const;
    std::optional<Price> best_ask() const;
    std::optional<Price> spread() const;

    std::vector<PriceLevel> bid_depth() const;
    std::vector<PriceLevel> ask_depth() const;

private:
    friend class marketmind::Market;

    [[nodiscard]] std::vector<Trade>
    preview_limit(const Order& order) const;

    void commit_limit(
        const Order& order,
        const std::vector<Trade>& trades
    );


    [[nodiscard]] std::unique_ptr<OrderBook>
    clone_active_state() const;

    void transfer_history_to(
        OrderBook& staged,
        std::optional<OrderId> accepted_id
    );

    std::map<Price, std::list<Order>, std::greater<Price>> bids_;
    std::map<Price, std::list<Order>> asks_;
    struct OrderLocation {
        Side side;
        Price price;
        std::list<Order>::iterator position;
    };

    std::unordered_map<OrderId, OrderLocation> active_orders_;
    std::unordered_set<OrderId> seen_ids_;
};

}
