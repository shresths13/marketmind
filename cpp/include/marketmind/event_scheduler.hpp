#pragma once

#include "order.hpp"

#include <compare>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <queue>
#include <variant>
#include <vector>

namespace marketmind {

using Timestamp = std::uint64_t;
using AgentId = std::uint64_t;

struct SubmitOrder {
    AgentId agent_id;
    hft::Order order;
};

struct CancelOrder {
    AgentId agent_id;
    hft::OrderId order_id;
};

using EventPayload = std::variant<SubmitOrder, CancelOrder>;

struct EventKey {
    Timestamp timestamp;
    std::uint32_t priority;
    std::uint64_t sequence;

    auto operator<=>(const EventKey&) const = default;
};

struct Event {
    EventKey key;
    EventPayload payload;
};

class EventScheduler {
public:
    EventKey schedule(
        Timestamp timestamp,
        std::uint32_t priority,
        EventPayload payload
    );

    [[nodiscard]] std::optional<Event> pop_next();

    [[nodiscard]] std::optional<Event> peek_next() const {
        if (queue_.empty()) {
            return std::nullopt;
        }

        return queue_.top();
    }


    [[nodiscard]] Timestamp now() const noexcept {
        return last_key_ ? last_key_->timestamp : 0;
    }

    [[nodiscard]] std::size_t pending() const noexcept {
        return queue_.size();
    }

    [[nodiscard]] bool empty() const noexcept {
        return queue_.empty();
    }

private:
    struct LaterEvent {
        bool operator()(
            const Event& lhs,
            const Event& rhs
        ) const noexcept {
            return lhs.key > rhs.key;
        }
    };

    std::priority_queue<
        Event,
        std::vector<Event>,
        LaterEvent
    > queue_;

    std::optional<EventKey> last_key_;
    std::uint64_t next_sequence_ = 0;
};

} // namespace marketmind
